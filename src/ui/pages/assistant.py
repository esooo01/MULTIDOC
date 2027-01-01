"""Hukuki Asistan sayfası: mevzuatta soru sorma ve şablondan Word taslağı."""

from __future__ import annotations

import streamlit as st

from src.ai.providers import build_llm_provider
from src.core.exceptions import AIProviderError
from src.legal.assistant import (
    CASE_TYPES, SYSTEM_PROMPT, build_docx, build_prompt, search,
)
from src.legal.checker import LAW_NAMES, MEVZUAT_DATE
from src.legal.verifier import verify_answer_citations
from src.services.container import ApplicationContainer
from src.ui.components import render_page_header

_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def render_assistant_page(container: ApplicationContainer) -> None:
    render_page_header(
        title="Hukuki Asistan",
        description="Kanun maddelerinde arama yapar ve yazışma taslağı hazırlar.",
        badge_text="Deneme Sürümü",
        badge_tone="amber",
    )
    st.warning(
        "Deneme sürümüdür, gerçek kişisel belge veya bilgi girmeyin. Sonuçlar hukuki görüş değildir."
    )
    ask, write = st.tabs(["Mevzuata Soru Sor", "Yazışma Hazırla"])
    with ask:
        _render_question(container)
    with write:
        _render_templates()


def _render_question(container: ApplicationContainer) -> None:
    st.caption("Kapsam: " + ", ".join(LAW_NAMES.values()) + f" (metinler: {MEVZUAT_DATE}).")
    question = st.text_input("Sorunuz", placeholder="Deneme süresi en fazla kaç ay olabilir?")
    if not st.button("Ara", type="primary") or not question.strip():
        return
    found = search(question)
    if not found:
        st.info("İlgili madde bulunamadı. Farklı kelimelerle deneyin.")
        return
    llm = build_llm_provider(container.config)
    if llm.is_available:
        try:
            with st.spinner("Cevap hazırlanıyor..."):
                answer = llm.analyze_text(SYSTEM_PROMPT, build_prompt(question, found))
            st.markdown(answer)
            report = verify_answer_citations(answer, found, LAW_NAMES)
            with st.expander("Kaynak atıf kontrolü", expanded=True):
                if report.status == "source_ids_verified":
                    st.success(
                        f"Cevaptaki {report.verified_count} mevzuat atfı, asistana verilen kaynak maddelerle eşleşti."
                    )
                    st.caption(
                        "Bu kontrol yalnızca kanun/madde kimliklerini ve uzun doğrudan alıntıları denetler; "
                        "hukuki yorumun doğruluğunu veya mevzuatın güncelliğini kanıtlamaz."
                    )
                elif report.status == "missing_citations":
                    st.error(
                        "Yanıtta açık bir madde atfı bulunamadı. Bu nedenle cevap kaynak atfı bakımından doğrulanamadı. "
                        "Yanıtı doğrulanmış hukuki bilgi olarak kabul etmeyin."
                    )
                else:
                    st.warning(
                        f"{report.unverified_count} atıf, asistana verilen kaynaklarla eşleşmedi veya belirsiz. "
                        "Yanıt uzman kontrolü olmadan kullanılmamalıdır."
                    )
                    for citation in report.citations:
                        if not citation.verified:
                            st.write(f"- {citation.reference}: {citation.detail}")
                if report.unsupported_quotes:
                    st.error("Aşağıdaki uzun alıntılar sağlanan madde metinlerinde aynen bulunamadı:")
                    for quote in report.unsupported_quotes:
                        st.write(f"- “{quote}”")
        except AIProviderError:
            st.error("Yapay zekâ cevabı alınamadı. İlgili maddeler aşağıda.")
    else:
        st.info("Yapay zekâ bağlı değil; ilgili olabilecek maddeler listeleniyor.")
    for law, number, text in found:
        with st.expander(f"{LAW_NAMES.get(law, law)} — {number}"):
            st.text(text)


def _render_templates() -> None:
    kind = st.selectbox("Yazı türü", ["Dava dilekçesi", "İhtarname"])
    petition = kind == "Dava dilekçesi"
    missing_mediation = False
    mediation = ""
    if petition:
        case = st.selectbox("Dava türü", list(CASE_TYPES))
        heading = st.text_input("Mahkeme", placeholder="... Mahkemesine")
        sender = st.text_input("Davacı (ad, T.C. kimlik no, adres)")
        lawyer = st.text_input("Davacı vekili (varsa)")
        other = st.text_input("Davalı (ad, adres)")
        subject = st.text_input("Konu")
        value = st.text_input("Dava değeri")
        facts = st.text_area("Olaylar ve her olayın delili", placeholder="1. ... (Delil: ...)")
        legal = st.text_input("Hukuki sebepler")
        demand = st.text_area("Talep sonucu")
        if CASE_TYPES[case]:
            mediation = st.text_input("Arabuluculuk son tutanağı (tarih ve numara)")
            missing_mediation = not mediation.strip()
            st.caption("Bu türde arabuluculuk genellikle dava şartıdır; istisnaları avukata sorun.")
            if case == "Tüketici uyuşmazlığı":
                st.caption("Parasal sınırın altındaki tüketici uyuşmazlıklarında hakem heyetine başvurulur.")
        sections = [("DAVACI", sender), ("VEKİLİ", lawyer), ("DAVALI", other), ("KONU", subject),
                    ("DAVA DEĞERİ", value), ("ARABULUCULUK SON TUTANAĞI", mediation),
                    ("AÇIKLAMALAR VE DELİLLER", facts), ("HUKUKİ SEBEPLER", legal),
                    ("SONUÇ VE İSTEM", demand)]
        required = [heading, sender, other, subject, facts, demand]
        title = "DAVA DİLEKÇESİ"
    else:
        heading, title = "İhtarname", ""
        sender = st.text_input("İhtar eden (ad, adres)")
        other = st.text_input("Muhatap (ad, adres)")
        subject = st.text_input("Konu")
        facts = st.text_area("Açıklamalar")
        demand = st.text_area("İstenen ve verilen süre")
        sections = [("İHTAR EDEN", sender), ("MUHATAP", other), ("KONU", subject),
                    ("AÇIKLAMALAR", facts), ("SONUÇ", demand)]
        required = [sender, other, subject, facts, demand]
    if missing_mediation:
        st.error("Arabuluculuk son tutanağı girilmeden dilekçe hazır sayılmaz.")
    elif not all(item.strip() for item in required):
        st.info("Taslağı indirmek için temel alanları doldurun.")
    else:
        st.download_button(
            "Word olarak indir", build_docx(title, heading, sections, sender.split(",")[0]),
            file_name="dilekce_taslagi.docx" if petition else "ihtarname_taslagi.docx", mime=_DOCX,
        )
