import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
from supabase import create_client, Client
import datetime

# --- CONFIGURAÇÃO DO SUPABASE ---
SUPABASE_URL = "https://pglljnfbiiobttpoqbid.supabase.co"
SUPABASE_KEY = "sb_publishable_Cxj_DgUMUp70WU8S2Tt3dA_mEH_y-iG"

@st.cache_resource
def init_supabase() -> Client:
    return create_client(SUPABASE_URL, SUPABASE_KEY)

supabase = init_supabase()

# --- ESTILO E DADOS DO MANUAL (ATBB) ---
st.set_page_config(page_title="ATBB - Registo de Jornada", layout="centered")
st.title("Auto Táxis Barros e Barbosa")
st.caption("Sistema de Gestão de Folhas Diárias")

# --- AUTENTICAÇÃO SIMPLES ---
if "user_email" not in st.session_state:
    st.session_state.user_email = None
if "is_admin" not in st.session_state:
    st.session_state.is_admin = False

if not st.session_state.user_email:
    st.subheader("Login Motorista / Gestão")
    email = st.text_input("Email do Motorista")
    senha = st.text_input("Senha / PIN", type="password")
    
    if st.button("Entrar"):
        res = supabase.table("motoristas").select("*").eq("email", email).execute()
        if res.data:
            st.session_state.user_email = email
            st.session_state.is_admin = res.data[0].get("is_admin", False)
            st.session_state.percentagem = res.data[0].get("percentagem", 35)
            st.rerun()
        else:
            st.error("Utilizador não encontrado. Contacte a gestão.")
    st.stop()

# --- MENU PRINCIPAL ---
st.sidebar.write(f"Conectado como: **{st.session_state.user_email}**")
if st.sidebar.button("Sair"):
    st.session_state.user_email = None
    st.rerun()

opcao = st.sidebar.radio("Navegação", ["Folha Diária", "Histórico Pessoal", "Área de Gestão"])

# --- 1. PREENCHIMENTO DA FOLHA DIÁRIA ---
if opcao == "Folha Diária":
    st.header("Registo de Folha Diária")
    
    viaturas_res = supabase.table("viaturas").select("licenca").execute()
    licencas = [v["licenca"] for v in viaturas_res.data]
    
    if not licencas:
        st.warning("Nenhuma licença/viatura registada na base de dados.")
        st.stop()
        
    licenca_sel = st.selectbox("Selecione a Licença da Viatura", licencas)
    
    folha_anterior = supabase.table("folhas_diarias")\
        .select("*")\
        .eq("licenca_viatura", licenca_sel)\
        .order("id", desc=True)\
        .limit(1)\
        .execute()
    
    ult_taximetro = folha_anterior.data[0]["taximetro_marca"] if folha_anterior.data else 0
    ult_kms = folha_anterior.data[0]["kms_marca"] if folha_anterior.data else 0
    
    data_jornada = st.date_input("Data da Jornada", datetime.date.today())
    
    st.subheader("Valores do Taxímetro & Quilometragem
