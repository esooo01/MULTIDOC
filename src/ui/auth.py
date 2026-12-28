"""Giriş ve kayıt ekranı."""

from __future__ import annotations

import os

import streamlit as st

from src.auth.accounts import Account, AccountStore, AuthError
from src.core.config import AppConfig
from src.ui.styles import inject_global_styles


def auth_enabled() -> bool:
    return os.getenv("MULTIDOC_AUTH", "1") != "0"


def require_user() -> Account:
    """Oturum yoksa giriş ekranını çizer ve sayfanın geri kalanını durdurur."""
    user = st.session_state.get("user")
    if user is not None:
        return user

    st.set_page_config(page_title="MULTIDOC AI — Giriş", page_icon="◈")
    inject_global_styles()
    config = AppConfig.from_env()
    store = AccountStore(config.data_dir / "accounts.db")

    st.title("MULTIDOC AI")
    login, register = st.tabs(["Giriş Yap", "Hesap Oluştur"])
    with login, st.form("login_form"):
        name = st.text_input("Kullanıcı adı", key="login_name")
        password = st.text_input("Parola", type="password", key="login_password")
        if st.form_submit_button("Giriş Yap", type="primary"):
            _sign_in(lambda: store.verify(name, password))

    with register, st.form("register_form"):
        if not store.has_accounts():
            st.info("İlk hesap, bu bilgisayardaki mevcut arşivi devralır.")
        code_required = os.getenv("KAYIT_KODU", "").strip()
        new_name = st.text_input("Kullanıcı adı", key="new_name")
        first = st.text_input("Parola (en az 8 karakter)", type="password", key="new_password")
        second = st.text_input("Parola (tekrar)", type="password", key="new_password_again")
        code = st.text_input("Kayıt kodu", key="new_code") if code_required else ""
        if st.form_submit_button("Hesap Oluştur"):
            if first != second:
                st.error("Parolalar aynı değil.")
            elif code.strip() != code_required:
                st.error("Kayıt kodu hatalı.")
            else:
                _sign_in(lambda: store.create(new_name, first))
    st.stop()


def _sign_in(action) -> None:
    try:
        account = action()
    except AuthError as exc:
        st.error(str(exc))
        return
    st.session_state.clear()
    st.session_state["user"] = account
    st.rerun()


def render_logout(user: Account) -> None:
    with st.sidebar:
        st.caption(f"Hesap: {user.username}")
        if st.button("Çıkış Yap", key="logout", width="stretch"):
            st.session_state.clear()  # seçimler ve sonuçlar sonraki kullanıcıya kalmasın
            st.rerun()
