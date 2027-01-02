"""Hukuki Asistan sayfası: mevzuatta soru sorma ve şablondan Word taslağı."""

from __future__ import annotations

import sqlite3

import streamlit as st

from src.ai.providers import build_llm_provider
from src.ai.web_search import web_answer
from src.core.exceptions import AIProviderError
from src.legal.assistant import (
    smart_search,
    CASE_TYPES, CORPUS_DB, PROJECT_ROOT, SYSTEM_PROMPT, build_docx, build_prompt,
    missing_laws, search,
)
from src.legal.checker import LAW_NAMES, MEVZUAT_DATE
from src.legal.corpus import corpus_status, law_metadata
from src.legal.legislation_updates import list_update_alerts, run_scheduled_update_check
from src.legal.verifier import verify_answer_citations
from src.services.container import ApplicationContainer
from src.ui.components import render_page_header

_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def render_assistant_page(container: ApplicationContainer) -> None:
    render_page_header(
        title="Hukuki Sohbet",
        description="Sorunuzu kanun maddelerinde ve gerekirse internette araştırır.",
        badge_text="Deneme Sürümü",
        badge_tone="amber",
    )
    st.warning(
        "Deneme sürümüdür, gerçek kişisel belge veya bilgi girmeyin. Sonuçlar hukuki görüş değildir."
    )
    chat, ask = st.tabs(["Sohbet", "Mevzuata Soru Sor"])
    with chat:
        _render_chat(container)
    with ask:
        _render_question(container)
    _render_coverage()


def render_writing_page() -> None:
    render_page_header(
        title="Yazışma Hazırlama",
        description="Dilekçe, ihtarname ve resmî yazı taslağı hazırlar.",
        badge_text="Deneme Sürümü",
        badge_tone="amber",
    )
    st.warning(
        "Deneme sürümüdür, gerçek kişisel bilgi girmeyin. Taslaklar hukuki görüş değildir."
    )
    _render_templates()


def _loaded_laws() -> dict[str, str]:
    """Yalnızca PDF'i projede olan kanunlar."""
    files = sorted((PROJECT_ROOT / "mevzuat").glob("*.pdf"))
    return {p.stem: LAW_NAMES.get(p.stem) or law_metadata(p.stem)["short_title"]
            for p in files if p.stem.isdigit()}


def _render_coverage() -> None:
    with st.expander("Mevzuat kapsamı ve güncellik"):
        counts = {}
        if CORPUS_DB.exists():
            try:
                counts = {row["law_no"]: row["article_count"] for row in corpus_status(CORPUS_DB)}
            except sqlite3.OperationalError:
                counts = {}  # henüz hiç arama yapılmadı
        loaded = _loaded_laws()
        for law, name in {**LAW_NAMES, **loaded}.items():
            if law not in loaded:
                st.write(f"- {name}: **eklenmedi**")
            elif law in counts:
                st.write(f"- {name}: {counts[law]} madde kaydı")
            else:
                st.write(f"- {name}: ilk aramada yüklenecek")
        if st.button("Resmî kaynakları kontrol et"):
            with st.spinner("Kontrol ediliyor..."):
                report = run_scheduled_update_check(CORPUS_DB, force=True)
            failed = sum(1 for c in report["checks"] if c["status"] in ("unavailable", "rejected_redirect"))
            st.caption(f"{report['checked_count']} kaynak kontrol edildi, {failed} kaynağa erişilemedi.")
        try:
            alerts = list_update_alerts(CORPUS_DB)
        except sqlite3.OperationalError:
            alerts = []  # kaynak kontrolü hiç çalışmamış
        for alert in alerts:
            st.warning(f"{alert['source_name']}: {alert['detail']} ({alert['observed_at'][:10]})")
        st.caption("Uyarı olmaması mevzuatın güncel olduğunu kanıtlamaz.")


def _render_question(container: ApplicationContainer) -> None:
    st.caption("Kapsam: " + ", ".join(_loaded_laws().values()) + f" (metinler: {MEVZUAT_DATE}).")
    question = st.text_input("Sorunuz", placeholder="Deneme süresi en fazla kaç ay olabilir?")
    if not st.button("Ara", type="primary") or not question.strip():
        return
    found = smart_search(question, build_llm_provider(container.config))
    for law in missing_laws(question):
        st.warning(f"Bu konu {LAW_NAMES[law]} kapsamında; bu kanun henüz sisteme eklenmedi.")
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
        with st.expander(f"{_loaded_laws().get(law, law)} — {number}"):
            st.text(text)


NO_SOURCE = "KAYNAK_YOK"
CHAT_PROMPT = SYSTEM_PROMPT + (
    " Kullanıcı bir olay anlatıyorsa ve bilgi eksikse, en fazla üç kısa soru sor."
    " İstenirse yazı taslağı hazırla; bilmediğin bilgileri [...] bırak."
    f" Maddeler son soruyu cevaplamıyorsa yalnızca {NO_SOURCE} yaz."
)
GENERAL_PROMPT = (
    "Yardımsever bir hukuk bilgi asistanısın. Türkçe, sade ve işe yarar cevap ver. "
    "Yalnızca 'bilmiyorum' veya 'resmî siteye bakın' deyip bırakma: bildiğin çerçeveyi, "
    "kişinin atabileceği adımları, gerekli belgeleri ve başvurulacak yeri anlat. "
    "Güncel olmayabilecek bir tutar veya oran verirsen hangi yıla ait olduğunu yaz ve "
    "değişmiş olabileceğini söyle. Bilmediğin rakamı, madde numarasını veya mahkeme "
    "kararını uydurma. Kanun metni veya hukuki görüş gibi sunma. Sonunda bilginin "
    "nereden doğrulanacağını yaz."
)


def _outside_sources(container, llm, talk: str) -> tuple[str, str]:
    """Kanunlarda cevap yoksa internet araştırması, o da olmazsa etiketli genel bilgi."""
    result = web_answer(container.config, talk)
    if result:
        text, sources, widget = result
        links = "\n".join(f"- [{title}]({url})" for title, url in sources)
        return (f"**İnternet araştırması (kanun metni değildir):**\n\n{text}\n\n"
                f"**Kaynaklar:**\n{links}"), widget
    text = llm.analyze_text(GENERAL_PROMPT, talk)
    return f"**Genel bilgi (yapay zekâ, kaynakla doğrulanmadı):**\n\n{text}", ""


def _render_chat(container: ApplicationContainer) -> None:
    history = st.session_state.setdefault("legal_chat", [])
    if history and st.button("Sohbeti temizle"):
        history.clear()
    box = st.container()
    message = st.chat_input("Olayınızı veya sorunuzu yazın")
    if message:
        history.append({"role": "user", "content": message})
        asked = [item["content"] for item in history if item["role"] == "user"]
        llm = build_llm_provider(container.config)
        with st.spinner("Maddeler aranıyor..."):
            query = message if len(message.split()) > 4 else " ".join(asked[-3:])
            found = smart_search(query, llm)
        widget = ""
        if not llm.is_available:
            reply = "Yapay zekâ bağlı değil. İlgili olabilecek maddeler: " + (", ".join(
                f"{_loaded_laws().get(law, law)} {number}" for law, number, _ in found) or "bulunamadı")
        else:
            talk = "\n".join(f"{item['role']}: {item['content']}" for item in history[-6:])
            try:
                with st.spinner("Cevap hazırlanıyor..."):
                    reply = llm.analyze_text(CHAT_PROMPT, build_prompt(talk, found)) if found else NO_SOURCE
                    if NO_SOURCE in reply:
                        reply, widget = _outside_sources(container, llm, talk)
                        found = []
                report = verify_answer_citations(reply, found, LAW_NAMES)
                if found and (report.unverified_count or report.unsupported_quotes):
                    reply += "\n\n**Dikkat:** Bazı atıflar kaynaklarla eşleşmedi; kontrol edin."
            except AIProviderError:
                reply = "Yapay zekâ cevabı alınamadı. Biraz sonra tekrar deneyin."
        history.append({"role": "assistant", "content": reply, "widget": widget})
    with box:
        for item in history:
            with st.chat_message(item["role"]):
                st.markdown(item["content"])
                if item.get("widget"):  # Google'ın arama önerisi gösterimi zorunlu
                    st.html(item["widget"])
        if history:
            st.download_button(
                "Son cevabı Word olarak indir",
                build_docx("TASLAK", "Hukuki Asistan", [("METİN", history[-1]["content"])], ""),
                file_name="taslak.docx", mime=_DOCX)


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
