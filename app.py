import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
from supabase import create_client, Client
import datetime
import re
import json
from pathlib import Path
from io import BytesIO

# --- CONFIGURAÇÃO DO SUPABASE ---
SUPABASE_URL = "https://pglljnfbiiobttpoqbid.supabase.co"
SUPABASE_KEY = "sb_publishable_Cxj_DgUMUp70WU8S2Tt3dA_mEH_y-iG"

@st.cache_resource
def init_supabase() -> Client:
    return create_client(SUPABASE_URL, SUPABASE_KEY)

supabase = init_supabase()

# --- ÍCONE ATBB_email.jpg (COM FALLBACK SEGURO) ---
LOGO_PATH = Path(__file__).parent / "ATBB_email.jpg"
PAGE_ICON = str(LOGO_PATH) if LOGO_PATH.exists() else "🚕"

# --- ESTILO E DADOS DO MANUAL (ATBB) ---
st.set_page_config(
    page_title="ATBB",
    page_icon=PAGE_ICON,
    layout="centered",
    initial_sidebar_state="collapsed"
)

st.markdown("""
<style>
    /* Tentar ocultar barras/ícones nativos do Streamlit na app */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header[data-testid="stHeader"] {display: none;}
    [data-testid="stToolbar"] {display: none !important;}
    [data-testid="stDecoration"] {display: none !important;}
    .stDeployButton {display: none !important;}

    /* Compactar contentor e aumentar legibilidade para ecrãs de telemóvel */
    .block-container {
        padding-top: 1rem !important;
        padding-bottom: 2.2rem !important;
        padding-left: 0.9rem !important;
        padding-right: 0.9rem !important;
        max-width: 740px;
    }

    html, body, [data-testid="stAppViewContainer"], p, label, .stMarkdown, .stCaption {
        font-size: 1.12rem !important;
        line-height: 1.45 !important;
    }

    h1, .stHeading h1 { font-size: 1.85rem !important; }
    h2, .stHeading h2 { font-size: 1.55rem !important; }
    h3, .stHeading h3 { font-size: 1.35rem !important; }

    /* Cabeçalho da empresa (apenas segunda linha, a negrito) */
    .brand-title {
        font-size: 1.5rem !important;
        font-weight: 700 !important;
        line-height: 1.25 !important;
        margin: 0 0 0.45rem 0 !important;
    }

    /* Campos de entrada maiores */
    input, textarea, div[data-baseweb="select"] > div {
        font-size: 1.12rem !important;
        min-height: 3rem !important;
    }

    /* Botões grandes para toque fácil */
    div.stButton > button {
        min-height: 3.5rem;
        font-size: 1.18rem !important;
        font-weight: 700 !important;
        border-radius: 11px !important;
    }

    @media (max-width: 600px) {
        html, body, [data-testid="stAppViewContainer"], p, label, .stMarkdown, .stCaption {
            font-size: 1.18rem !important;
        }
        .brand-title {
            font-size: 1.38rem !important;
        }
        div.stButton > button {
            min-height: 3.7rem;
            font-size: 1.2rem !important;
        }
    }
</style>
""", unsafe_allow_html=True)

st.markdown('<p class="brand-title">Auto Táxis Barros e Barbosa</p>', unsafe_allow_html=True)

# --- HELPERS ---
def carregar_mapa_motoristas() -> dict[str, str]:
    try:
        res = supabase.table("motoristas").select("email, nome").execute()
        mapa = {}
        for m in (res.data or []):
            codigo = str(m.get("email") or "").strip()
            nome = str(m.get("nome") or "").strip()
            if codigo:
                mapa[codigo] = nome
        return mapa
    except Exception:
        return {}

def formatar_motorista(codigo: str | None, mapa_nomes: dict[str, str] | None = None) -> str:
    cod = str(codigo or "").strip()
    if not cod:
        return ""
    mapa = mapa_nomes if mapa_nomes is not None else st.session_state.get("motoristas_mapa", {})
    nome = str(mapa.get(cod) or "").strip()
    return f"{nome} ({cod})" if nome else cod

def limpar_df_para_supabase(df: pd.DataFrame, tabela: str) -> list[dict]:
    df_clean = df.copy()
    df_clean = df_clean.where(pd.notnull(df_clean), None)

    for col in ["Unnamed: 0"]:
        if col in df_clean.columns:
            df_clean = df_clean.drop(columns=[col])

    for col in df_clean.columns:
        if pd.api.types.is_datetime64_any_dtype(df_clean[col]):
            df_clean[col] = df_clean[col].dt.strftime("%Y-%m-%d")

    registos = df_clean.to_dict(orient="records")
    resultado = []
    for r in registos:
        item = {}
        for k, v in r.items():
            if isinstance(v, float) and pd.isna(v):
                v = None
            if isinstance(v, datetime.date) and not isinstance(v, datetime.datetime):
                v = v.isoformat()
            elif isinstance(v, datetime.datetime):
                v = v.date().isoformat()
            if k == "id" and v is not None:
                try:
                    v = int(v)
                except (ValueError, TypeError):
                    pass
            item[k] = v
        if tabela == "folhas_diarias" and item.get("id") in ("", None):
            item.pop("id", None)
        resultado.append(item)
    return resultado

def ler_ficheiro_importacao(uploaded_file) -> pd.DataFrame:
    nome = uploaded_file.name.lower()
    if nome.endswith(".xlsx") or nome.endswith(".xls"):
        return pd.read_excel(uploaded_file)
    if nome.endswith(".txt"):
        raw = uploaded_file.getvalue()
        sep = "\t" if b"\t" in raw[:1024] else ","
        return pd.read_csv(BytesIO(raw), sep=sep)
    return pd.read_csv(uploaded_file)

# --- FUNÇÕES PARA TALÃO 58MM (FONTE MAIOR + BOTÃO POR CIMA) ---
def construir_texto_talao(data_j, licenca, user_id, tax_i, tax_f, tax_ef, kms_i, kms_f, kms_ef, fat_km, perc, v_perc, resto, v_gas, v_mb, v_cred, tot_emp) -> str:
    motorista_label = formatar_motorista(user_id)
    return (
        "AUTO TAXIS B&B\n"
        f"Data:{data_j} Lic:{licenca}\n"
        f"Mot:{motorista_label}\n"
        "------------------------\n"
        f"Tax I:{tax_i:.2f} F:{tax_f:.2f}\n"
        f"Efectuado: {tax_ef:.2f} EUR\n"
        f"Kms I:{kms_i:.0f} F:{kms_f:.0f}\n"
        f"Kms:{kms_ef:.0f} ({fat_km:.2f}/km)\n"
        "------------------------\n"
        f"Perc({perc:.0f}%): -{v_perc:.2f}\n"
        f"Resto: {resto:.2f}\n"
        f"Gasoleo: -{v_gas:.2f}\n"
        f"MB: -{v_mb:.2f} Cred:-{v_cred:.2f}\n"
        "------------------------\n"
        f"TOTAL ENV: {tot_emp:.2f} EUR"
    )

def construir_texto_talao_de_registo(reg: dict) -> str:
    tax_i = float(reg.get("taximetro_marcava") or 0)
    tax_f = float(reg.get("taximetro_marca") or 0)
    kms_i = int(round(float(reg.get("kms_marcava") or 0)))
    kms_f = int(round(float(reg.get("kms_marca") or 0)))
    tax_ef = float(reg.get("taximetro_efectuado") or max(0.0, tax_f - tax_i))
    kms_ef = int(round(float(reg.get("kms_efectuado") or max(0, kms_f - kms_i))))
    fat_km = float(reg.get("faturado_por_km") or (tax_ef / kms_ef if kms_ef > 0 else 0.0))
    perc = float(reg.get("percentagem_aplicada") or 0)
    v_perc = float(reg.get("valor_percentagem") or (tax_ef * perc / 100.0))
    resto = tax_ef - v_perc
    v_gas = float(reg.get("combustivel_euros") or 0)
    v_mb = float(reg.get("mb") or 0)
    v_cred = float(reg.get("creditos") or 0)
    tot_emp = float(reg.get("total_empresa") or (resto - v_gas - v_mb - v_cred))
    return construir_texto_talao(
        str(reg.get("data") or "")[:10],
        str(reg.get("licenca_viatura") or ""),
        str(reg.get("motorista_email") or ""),
        tax_i, tax_f, tax_ef, kms_i, kms_f, kms_ef,
        fat_km, perc, v_perc, resto, v_gas, v_mb, v_cred, tot_emp
    )

def render_bloco_impressao_58mm(titulo: str, texto_talao: str, key_prefix: str = "print", bloqueado: bool = False):
    payload_js = json.dumps(texto_talao)
    disabled_attr = "disabled" if bloqueado else ""
    bg_color = "#94a3b8" if bloqueado else "#0f766e"
    talao_html = f"""
    <script>
    function imprimir_{key_prefix}() {{
        var txt = {payload_js};
        var janela = window.open('', '', 'width=320,height=650');
        janela.document.write('<html><head><title>ATBB</title>');
        janela.document.write('<style>');
        janela.document.write('@page {{ size: 58mm auto; margin: 0; }}');
        janela.document.write('body {{ font-family: monospace; font-size: 12.5px; font-weight: 600; line-height: 1.32; width: 54mm; margin: 0; padding: 2mm; white-space: pre-wrap; word-break: break-word; }}');
        janela.document.write('</style></head><body>');
        janela.document.write(txt.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'));
        janela.document.write('</body></html>');
        janela.document.close();
        janela.focus();
        setTimeout(function() {{ janela.print(); janela.close(); }}, 200);
    }}
    </script>
    <button {disabled_attr} onclick="imprimir_{key_prefix}()" style="
        background-color: {bg_color};
        color: white;
        border: none;
        padding: 15px 18px;
        font-size: 18px;
        font-weight: 700;
        border-radius: 11px;
        cursor: {'not-allowed' if bloqueado else 'pointer'};
        width: 100%;
        box-shadow: 0 2px 6px rgba(0,0,0,0.18);
    ">
        🖨️ {titulo}
    </button>
    """
    components.html(talao_html, height=78)
    st.code(texto_talao, language=None)

def mostrar_talao(data_j, licenca, user_id, tax_i, tax_f, tax_ef, kms_i, kms_f, kms_ef, fat_km, perc, v_perc, resto, v_gas, v_mb, v_cred, tot_emp, key_prefix="talao"):
    texto_talao = construir_texto_talao(
        data_j, licenca, user_id, tax_i, tax_f, tax_ef,
        kms_i, kms_f, kms_ef, fat_km, perc, v_perc, resto, v_gas, v_mb, v_cred, tot_emp
    )
    render_bloco_impressao_58mm("IMPRIMIR TALÃO (58mm)", texto_talao, key_prefix=key_prefix)

def construir_resumo_semana_58mm(registos: list[dict], user_id: str, data_inicio: datetime.date, data_fim: datetime.date) -> str:
    motorista_label = formatar_motorista(user_id)
    linhas = [
        "AUTO TAXIS B&B - SEMANA",
        f"Mot:{motorista_label}",
        f"Inicio:{data_inicio}",
        f"Fim   :{data_fim}",
        "------------------------",
    ]
    tot_tax = 0.0
    tot_perc = 0.0
    tot_resto = 0.0
    tot_lit = 0.0
    tot_gas = 0.0
    tot_mb = 0.0
    tot_cred = 0.0
    tot_kms = 0
    tot_env = 0.0

    for r in registos:
        d = str(r.get("data") or "")[:10]
        lic = str(r.get("licenca_viatura") or "")
        tax_i = float(r.get("taximetro_marcava") or 0)
        tax_f = float(r.get("taximetro_marca") or 0)
        tax_ef = float(r.get("taximetro_efectuado") or max(0.0, tax_f - tax_i))
        kms_i = int(round(float(r.get("kms_marcava") or 0)))
        kms_f = int(round(float(r.get("kms_marca") or 0)))
        kms_ef = int(round(float(r.get("kms_efectuado") or max(0, kms_f - kms_i))))
        fat_km = float(r.get("faturado_por_km") or (tax_ef / kms_ef if kms_ef > 0 else 0.0))
        perc = float(r.get("percentagem_aplicada") or 0)
        v_perc = float(r.get("valor_percentagem") or (tax_ef * perc / 100.0))
        resto = tax_ef - v_perc
        lit = float(r.get("combustivel_litros") or 0)
        gas = float(r.get("combustivel_euros") or 0)
        mb = float(r.get("mb") or 0)
        cred = float(r.get("creditos") or 0)
        env = float(r.get("total_empresa") or (resto - gas - mb - cred))

        tot_tax += tax_ef
        tot_perc += v_perc
        tot_resto += resto
        tot_lit += lit
        tot_gas += gas
        tot_mb += mb
        tot_cred += cred
        tot_kms += kms_ef
        tot_env += env

        linhas.extend([
            f"[{d}] Lic:{lic}",
            f"Tax:{tax_i:.2f}->{tax_f:.2f}={tax_ef:.2f}",
            f"Kms:{kms_i}->{kms_f}={kms_ef} ({fat_km:.2f}/km)",
            f"Perc({perc:.0f}%):-{v_perc:.2f} Resto:{resto:.2f}",
            f"Gas:{lit:.1f}L (-{gas:.2f})",
            f"MB:-{mb:.2f} Cred:-{cred:.2f}",
            f"ENV DIA: {env:.2f} EUR",
            "------------------------",
        ])

    linhas.extend([
        f"Registos : {len(registos)}",
        f"Tax.Efect: {tot_tax:.2f} EUR",
        f"Kms.Efect: {tot_kms} km",
        f"Perc.Tot : -{tot_perc:.2f}",
        f"Resto.Tot: {tot_resto:.2f}",
        f"Gas.Tot  : {tot_lit:.1f}L (-{tot_gas:.2f})",
        f"MB.Tot   : -{tot_mb:.2f}",
        f"Cred.Tot : -{tot_cred:.2f}",
        f"TOTAL ENV: {tot_env:.2f} EUR",
    ])
    return "\n".join(linhas)

# --- AUTENTICAÇÃO COM UTILIZADOR/ID E PASSWORD ---
if "user_email" not in st.session_state:
    st.session_state.user_email = None
if "is_admin" not in st.session_state:
    st.session_state.is_admin = False
if "nav_opcao" not in st.session_state:
    st.session_state.nav_opcao = "Menu"
if "motoristas_mapa" not in st.session_state:
    st.session_state.motoristas_mapa = {}
if "ultimo_talao" not in st.session_state:
    st.session_state.ultimo_talao = None

if not st.session_state.user_email:
    st.subheader("Entrar")
    user_id = st.text_input("Utilizador / ID do Motorista")
    senha = st.text_input("Password / PIN", type="password")

    if st.button("Entrar", use_container_width=True):
        user_clean = user_id.strip()
        senha_clean = senha.strip()
        if not user_clean or not senha_clean:
            st.error("Por favor, preencha o Utilizador / ID e a Password.")
        else:
            res = supabase.table("motoristas").select("*").eq("email", user_clean).execute()
            if res.data:
                reg_m = res.data[0]
                if not reg_m.get("ativo", True):
                    st.error("Este utilizador está inativo. Contacte a gestão.")
                elif senha_clean == str(reg_m.get("password") or ""):
                    mapa = carregar_mapa_motoristas()
                    nome_atual = str(reg_m.get("nome") or "").strip()
                    if nome_atual:
                        mapa[user_clean] = nome_atual
                    st.session_state.motoristas_mapa = mapa
                    st.session_state.user_email = user_clean
                    st.session_state.is_admin = reg_m.get("is_admin", False)
                    st.session_state.percentagem = reg_m.get("percentagem", 35)
                    st.session_state.nav_opcao = "Menu"
                    st.session_state.ultimo_talao = None
                    st.rerun()
                else:
                    st.error("Password incorreta.")
            else:
                st.error("Utilizador / ID não encontrado. Contacte a gestão.")
    st.stop()

if not st.session_state.motoristas_mapa:
    st.session_state.motoristas_mapa = carregar_mapa_motoristas()

opcao = st.session_state.nav_opcao

# --- ECRÃ INICIAL (MENU) vs ECRÃ ATIVO (APENAS VOLTAR) ---
if opcao == "Menu":
    col_info, col_sair = st.columns([3, 1])
    with col_info:
        st.caption(f"Motorista: **{formatar_motorista(st.session_state.user_email)}**")
    with col_sair:
        if st.button("Sair", use_container_width=True):
            st.session_state.user_email = None
            st.session_state.is_admin = False
            st.session_state.nav_opcao = "Menu"
            st.session_state.ultimo_talao = None
            st.rerun()

    st.divider()
    if st.button("📝 Registo Diário", use_container_width=True, type="primary"):
        st.session_state.ultimo_talao = None
        st.session_state.nav_opcao = "Folha Diária"
        st.rerun()
    if st.button("📄 Histórico", use_container_width=True):
        st.session_state.ultimo_talao = None
        st.session_state.nav_opcao = "Histórico Pessoal"
        st.rerun()
    if st.session_state.is_admin:
        if st.button("⚙️ Área de Gestão", use_container_width=True):
            st.session_state.ultimo_talao = None
            st.session_state.nav_opcao = "Área de Gestão"
            st.rerun()
    st.stop()

col_voltar, col_motorista = st.columns([1.4, 2.6])
with col_voltar:
    if st.button("← Menu", use_container_width=True):
        st.session_state.ultimo_talao = None
        st.session_state.nav_opcao = "Menu"
        st.rerun()
with col_motorista:
    st.caption(f"**{formatar_motorista(st.session_state.user_email)}**")

st.divider()

# --- 1. PREENCHIMENTO / CONSULTA DA FOLHA DIÁRIA ---
if opcao == "Folha Diária":
    if st.session_state.ultimo_talao:
        st.success("Registo gravado com sucesso! Pronto para imprimir.")
        render_bloco_impressao_58mm(
            "IMPRIMIR TALÃO (58mm)",
            st.session_state.ultimo_talao,
            key_prefix="pos_gravacao"
        )
        if st.button("➕ Novo Registo", use_container_width=True, type="primary"):
            st.session_state.ultimo_talao = None
            st.rerun()
        st.stop()

    st.header("Registo de Folha Diária")

    viaturas_res = supabase.table("viaturas").select("licenca, ativa").execute()
    licencas = [v["licenca"] for v in viaturas_res.data if v.get("ativa", True)]

    if not licencas:
        st.warning("Nenhuma licença/viatura ativa registada na base de dados.")
        st.stop()

    licenca_sel = st.selectbox(
        "Selecione a Licença da Viatura",
        licencas,
        index=None,
        placeholder="Escolha uma licença..."
    )

    if st.button("🖨️ Imprimir Último Registo", use_container_width=True):
        query_ult = supabase.table("folhas_diarias").select("*")
        if licenca_sel:
            query_ult = query_ult.eq("licenca_viatura", licenca_sel)
        else:
            query_ult = query_ult.eq("motorista_email", st.session_state.user_email)
        res_ult = query_ult.order("data", desc=True).order("id", desc=True).limit(1).execute()
        if res_ult.data:
            st.session_state.ultimo_talao = construir_texto_talao_de_registo(res_ult.data[0])
            st.rerun()
        else:
            st.info("Não existe nenhum registo anterior para imprimir.")

    data_jornada = st.date_input(
        "Data da Jornada",
        value=None
    )

    if not licenca_sel or not data_jornada:
        st.info("Escolha a **Licença** e a **Data** para começar.")
        st.stop()

    data_str = str(data_jornada)

    res_existentes = supabase.table("folhas_diarias")\
        .select("*")\
        .eq("licenca_viatura", licenca_sel)\
        .eq("data", data_str)\
        .order("id", desc=False)\
        .execute()

    modo_acao = "➕ Registar Novo Registo"
    reg_consultar = None

    if res_existentes.data:
        opcoes_dia = [
            f"👁️ Consultar #{r['id']} ({formatar_motorista(r.get('motorista_email', ''))})"
            for r in res_existentes.data
        ] + ["➕ Registar Novo Registo"]
        st.info(f"Já existem **{len(res_existentes.data)}** registo(s) para **{licenca_sel}** em **{data_str}**. Pode imprimir de imediato ou escolher registar novo.")
        escolha_dia = st.radio("Registo do dia", opcoes_dia, index=0, horizontal=False)
        if escolha_dia != "➕ Registar Novo Registo":
            idx = opcoes_dia.index(escolha_dia)
            reg_consultar = res_existentes.data[idx]
            modo_acao = "consultar"

    if modo_acao == "consultar" and reg_consultar is not None:
        reg = reg_consultar
        st.caption(f"A visualizar registo **#{reg['id']}** — Motorista: **{formatar_motorista(reg.get('motorista_email', ''))}** (apenas leitura).")

        tax_i = float(reg.get("taximetro_marcava", 0) or 0)
        tax_f = float(reg.get("taximetro_marca", 0) or 0)
        kms_i = int(round(float(reg.get("kms_marcava", 0) or 0)))
        kms_f = int(round(float(reg.get("kms_marca", 0) or 0)))
        tax_ef = float(reg.get("taximetro_efectuado", max(0.0, tax_f - tax_i)) or 0)
        kms_ef = int(round(float(reg.get("kms_efectuado", max(0, kms_f - kms_i)) or 0)))
        fat_km = float(reg.get("faturado_por_km", (tax_ef / kms_ef if kms_ef > 0 else 0.0)) or 0)
        perc = float(reg.get("percentagem_aplicada", 0) or 0)
        v_perc = float(reg.get("valor_percentagem", 0) or 0)
        resto = tax_ef - v_perc
        litros = float(reg.get("combustivel_litros", 0) or 0)
        v_gas = float(reg.get("combustivel_euros", 0) or 0)
        v_mb = float(reg.get("mb", 0) or 0)
        v_cred = float(reg.get("creditos", 0) or 0)
        tot_emp = float(reg.get("total_empresa", 0) or 0)

        mostrar_talao(
            data_str, licenca_sel, reg.get("motorista_email", ""),
            tax_i, tax_f, tax_ef, kms_i, kms_f, kms_ef,
            fat_km, perc, v_perc, resto, v_gas, v_mb, v_cred, tot_emp,
            key_prefix=f"ro_{reg['id']}"
        )

        st.subheader("Taxímetro & Quilómetros (Leitura)")
        col1, col2 = st.columns(2)
        with col1:
            st.number_input("Taxímetro MARCAVA (Inicial)", value=tax_i, disabled=True, key="ro_tax_i")
            st.number_input("Kms MARCAVA (Inicial)", value=kms_i, step=1, format="%d", disabled=True, key="ro_kms_i")
        with col2:
            st.number_input("Taxímetro MARCA (Final)", value=tax_f, disabled=True, key="ro_tax_f")
            st.number_input("Kms MARCA (Final)", value=kms_f, step=1, format="%d", disabled=True, key="ro_kms_f")

        if reg.get("justificacao_alteracao"):
            st.text_area("Justificação (Alteração dos valores iniciais)", value=reg["justificacao_alteracao"], disabled=True, key="ro_just_i")

        st.write(f"**Taxímetro Efectuado:** {tax_ef:.2f} €")
        st.write(f"**Kms Efectuados:** {kms_ef:.0f} km")
        st.write(f"**Valor Faturado por Km:** {fat_km:.2f} € / km")

        if reg.get("justificacao_km_baixo"):
            st.text_area("Justificação (Faturação por km abaixo de 0,70 €)", value=reg["justificacao_km_baixo"], disabled=True, key="ro_just_km")

        st.subheader("Deduções e Abastecimento (Leitura)")
        st.number_input("Percentagem Motorista (%) — Apenas informativo", value=perc, disabled=True, key="ro_perc")
        st.number_input("Litros Combustível", value=litros, disabled=True, key="ro_lit")
        st.number_input("Valor Combustível (€)", value=v_gas, disabled=True, key="ro_gas")

        col_mb, col_cred = st.columns(2)
        with col_mb:
            st.number_input("Total Multibanco (MB) (€)", value=v_mb, disabled=True, key="ro_mb")
        with col_cred:
            st.number_input("Total Créditos (€)", value=v_cred, disabled=True, key="ro_cred")

        st.markdown(f"### **TOTAL ENVELOPE (Empresa): {tot_emp:.2f} €**")
        st.stop()

    res_anterior = supabase.table("folhas_diarias")\
        .select("*")\
        .eq("licenca_viatura", licenca_sel)\
        .lte("data", data_str)\
        .order("data", desc=True)\
        .order("id", desc=True)\
        .limit(1)\
        .execute()

    res_posterior = supabase.table("folhas_diarias")\
        .select("*")\
        .eq("licenca_viatura", licenca_sel)\
        .gt("data", data_str)\
        .order("data", desc=False)\
        .order("id", desc=False)\
        .limit(1)\
        .execute()

    reg_ant = res_anterior.data[0] if res_anterior.data else None
    reg_post = res_posterior.data[0] if res_posterior.data else None

    ult_taximetro = float(reg_ant["taximetro_marca"]) if reg_ant else None
    ult_kms = int(round(float(reg_ant["kms_marca"]))) if reg_ant else None

    if reg_ant:
        st.caption(f"Registo anterior: **{reg_ant['data']}** (Kms: {int(round(float(reg_ant['kms_marca'])))} | Tax.: {float(reg_ant['taximetro_marca']):.2f} €)")
    if reg_post:
        st.caption(f"Registo posterior: **{reg_post['data']}** (Kms: {int(round(float(reg_post['kms_marcava'])))} | Tax.: {float(reg_post['taximetro_marcava']):.2f} €)")

    st.subheader("Valores do Taxímetro & Quilometragem")

    if reg_ant is None:
        alterar_iniciais = False
        iniciais_bloqueados = False
    else:
        alterar_iniciais = st.checkbox("Corrigir/Alterar valores iniciais recuperados?")
        iniciais_bloqueados = not alterar_iniciais

    justificacao = ""

    col1, col2 = st.columns(2)
    with col1:
        tax_inicial = st.number_input(
            "Taxímetro MARCAVA (Inicial)",
            value=ult_taximetro,
            placeholder="Valor inicial",
            disabled=iniciais_bloqueados
        )
        kms_inicial = st.number_input(
            "Kms MARCAVA (Inicial)",
            value=ult_kms,
            step=1,
            format="%d",
            placeholder="Kms iniciais",
            disabled=iniciais_bloqueados
        )

    with col2:
        tax_final = st.number_input(
            "Taxímetro MARCA (Final)",
            value=None,
            placeholder="Valor final"
        )
        kms_final = st.number_input(
            "Kms MARCA (Final)",
            value=None,
            step=1,
            format="%d",
            placeholder="Kms finais"
        )

    if alterar_iniciais:
        justificacao = st.text_area("Justificação obrigatória para alteração dos dados iniciais:")

    tax_efectuado = max(0.0, tax_final - tax_inicial) if (tax_final is not None and tax_inicial is not None) else 0.0
    kms_efectuado = max(0, kms_final - kms_inicial) if (kms_final is not None and kms_inicial is not None) else 0
    faturado_por_km = (tax_efectuado / kms_efectuado) if kms_efectuado > 0 else 0.0

    erro_kms_anterior = False
    erro_kms_posterior = False

    if kms_inicial is not None and reg_ant is not None:
        kms_ant_final = int(round(float(reg_ant["kms_marca"])))
        if kms_inicial < kms_ant_final:
            erro_kms_anterior = True
            st.error(f"Kms Iniciais ({kms_inicial:.0f}) inferiores aos Kms Finais de {reg_ant['data']} ({kms_ant_final:.0f}).")

    if kms_final is not None and reg_post is not None:
        kms_post_inicial = int(round(float(reg_post["kms_marcava"])))
        if kms_final > kms_post_inicial:
            erro_kms_posterior = True
            st.error(f"Kms Finais ({kms_final:.0f}) superiores aos Kms Iniciais de {reg_post['data']} ({kms_post_inicial:.0f}).")

    st.write(f"**Taxímetro Efectuado:** {tax_efectuado:.2f} €")
    st.write(f"**Kms Efectuados:** {kms_efectuado:.0f} km")
    st.write(f"**Valor Faturado por Km:** {faturado_por_km:.2f} € / km")

    alerta_km_baixo = (kms_efectuado > 0 and faturado_por_km < 0.70)
    justificacao_km_baixo = ""
    if alerta_km_baixo:
        st.warning("Faturação por km percorrido muito baixo, por favor coloque uma justificação no campo abaixo:")
        justificacao_km_baixo = st.text_area("Justificação obrigatória (Faturação por km abaixo de 0,70 €):")

    st.subheader("Deduções e Abastecimento")
    perc_motorista = float(st.session_state.percentagem)
    st.number_input("Percentagem Motorista (%) — Apenas informativo", value=perc_motorista, disabled=True)
    valor_perc = (tax_efectuado * perc_motorista) / 100.0
    resto = tax_efectuado - valor_perc

    litros_gas_input = st.number_input("Litros Combustível", value=None, placeholder="0.00")
    valor_gas_input = st.number_input("Valor Combustível (€)", value=None, placeholder="0.00")

    col_mb, col_cred = st.columns(2)
    with col_mb:
        valor_mb_input = st.number_input("Total Multibanco (MB) (€)", value=None, placeholder="0.00")
    with col_cred:
        valor_creditos_input = st.number_input("Total Créditos (€)", value=None, placeholder="0.00")

    litros_gas = litros_gas_input if litros_gas_input is not None else 0.0
    valor_gas = valor_gas_input if valor_gas_input is not None else 0.0
    valor_mb = valor_mb_input if valor_mb_input is not None else 0.0
    valor_creditos = valor_creditos_input if valor_creditos_input is not None else 0.0
    total_mb_creditos = valor_mb + valor_creditos

    if tax_efectuado > 0 and total_mb_creditos > tax_efectuado:
        st.error(f"Total MB + Créditos ({total_mb_creditos:.2f} €) superior à faturação diária ({tax_efectuado:.2f} €).")
    elif tax_efectuado == 0 and total_mb_creditos > 0:
        st.error(f"Total MB + Créditos ({total_mb_creditos:.2f} €) superior à faturação diária (0.00 €).")

    total_empresa = resto - valor_gas - total_mb_creditos
    st.markdown(f"### **TOTAL ENVELOPE (Empresa): {total_empresa:.2f} €**")

    if st.button("Gravar Folha Diária", use_container_width=True):
        if tax_inicial is None or kms_inicial is None or tax_final is None or kms_final is None:
            st.error("É obrigatório preencher os valores Iniciais e Finais de Taxímetro e Kms!")
        elif erro_kms_anterior or erro_kms_posterior:
            st.error("Não é possível gravar devido a inconsistência nos quilómetros.")
        elif kms_final < kms_inicial:
            st.error("Os Kms Finais não podem ser inferiores aos Kms Iniciais!")
        elif alterar_iniciais and not justificacao.strip():
            st.error("É obrigatório indicar uma justificação para alterar os valores iniciais!")
        elif alerta_km_baixo and not justificacao_km_baixo.strip():
            st.error("É obrigatório preencher a justificação para faturação por km abaixo de 0,70 €!")
        else:
            nova_folha = {
                "data": data_str,
                "turno": "unico",
                "motorista_email": st.session_state.user_email,
                "licenca_viatura": licenca_sel,
                "taximetro_marcava": tax_inicial,
                "taximetro_marca": tax_final,
                "kms_marcava": int(kms_inicial),
                "kms_marca": int(kms_final),
                "percentagem_aplicada": perc_motorista,
                "valor_percentagem": valor_perc,
                "combustivel_litros": litros_gas,
                "combustivel_euros": valor_gas,
                "mb": valor_mb,
                "creditos": valor_creditos,
                "mb_creditos": total_mb_creditos,
                "faturado_por_km": round(faturado_por_km, 2),
                "justificacao_km_baixo": justificacao_km_baixo.strip() if alerta_km_baixo else None,
                "total_empresa": total_empresa,
                "alteracao_manual": alterar_iniciais,
                "justificacao_alteracao": justificacao.strip() if alterar_iniciais else None
            }
            supabase.table("folhas_diarias").insert(nova_folha).execute()
            st.session_state.ultimo_talao = construir_texto_talao(
                data_str, licenca_sel, st.session_state.user_email,
                tax_inicial, tax_final, tax_efectuado, kms_inicial, kms_final, kms_efectuado,
                faturado_por_km, perc_motorista, valor_perc, resto, valor_gas, valor_mb, valor_creditos, total_empresa
            )
            st.rerun()

# --- 2. HISTÓRICO DO MOTORISTA (ÚLTIMA SEMANA / MÁX. 7 DIAS) ---
elif opcao == "Histórico Pessoal":
    st.header("Histórico — Última Semana")
    hoje = datetime.date.today()

    col_di, col_df = st.columns(2)
    with col_di:
        data_inicio = st.date_input("Data de Início", value=hoje - datetime.timedelta(days=6), key="hist_di")
    with col_df:
        data_fim = st.date_input("Data de Fim", value=hoje, key="hist_df")

    intervalo_invalido = data_fim < data_inicio
    dias_intervalo = (data_fim - data_inicio).days + 1
    bloqueio_7_dias = (not intervalo_invalido) and (dias_intervalo > 7)

    if intervalo_invalido:
        st.error("A Data de Fim não pode ser anterior à Data de Início.")
    elif bloqueio_7_dias:
        st.error(f"Regra de bloqueio: o período selecionado tem {dias_intervalo} dias. Só é permitida a impressão até 7 dias.")
    else:
        st.caption(f"Período válido: **{data_inicio}** a **{data_fim}** ({dias_intervalo} dia(s) / máx. 7).")

    res = supabase.table("folhas_diarias")\
        .select("*")\
        .eq("motorista_email", st.session_state.user_email)\
        .gte("data", str(data_inicio))\
        .lte("data", str(data_fim))\
        .order("data", desc=True)\
        .order("id", desc=True)\
        .execute()

    if res.data:
        texto_semana = construir_resumo_semana_58mm(res.data, st.session_state.user_email, data_inicio, data_fim)
        render_bloco_impressao_58mm(
            "IMPRIMIR ÚLTIMA SEMANA (58mm)",
            texto_semana,
            key_prefix="semana",
            bloqueado=(intervalo_invalido or bloqueio_7_dias)
        )

        df = pd.DataFrame(res.data)
        if "motorista_email" in df.columns:
            df["motorista"] = df["motorista_email"].apply(formatar_motorista)
        colunas_ver = [
            "data", "licenca_viatura", "motorista", "taximetro_efectuado",
            "kms_efectuado", "faturado_por_km", "combustivel_litros",
            "combustivel_euros", "mb", "creditos", "total_empresa"
        ]
        colunas_existentes = [c for c in colunas_ver if c in df.columns]
        st.dataframe(df[colunas_existentes], use_container_width=True)
    else:
        st.info(f"Sem registos entre {data_inicio} e {data_fim}.")

# --- 3. ÁREA EXCLUSIVA DE GESTÃO (ADMIN) ---
elif opcao == "Área de Gestão":
    if not st.session_state.is_admin:
        st.error("Acesso restrito apenas à gestão.")
        st.stop()

    st.header("Painel de Controlo da Gestão")

    tab_io, tab_folhas, tab_viaturas, tab_motoristas = st.tabs([
        "Exportar / Importar",
        "Folhas Diárias",
        "Veículos",
        "Motoristas"
    ])

    with tab_io:
        st.subheader("Exportar Registos")
        tabela_exp = st.selectbox("Tabela a exportar", ["folhas_diarias", "viaturas", "motoristas"], key="exp_tab")
        res_exp = supabase.table(tabela_exp).select("*").execute()

        if res_exp.data:
            df_exp = pd.DataFrame(res_exp.data)
            st.dataframe(df_exp, use_container_width=True)

            out_xlsx = BytesIO()
            with pd.ExcelWriter(out_xlsx, engine="xlsxwriter") as writer:
                df_exp.to_excel(writer, sheet_name=tabela_exp[:31], index=False)

            c_d1, c_d2 = st.columns(2)
            with c_d1:
                st.download_button(
                    label=f"Descarregar {tabela_exp} (.xlsx)",
                    data=out_xlsx.getvalue(),
                    file_name=f"{tabela_exp}_atbb.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )
            with c_d2:
                st.download_button(
                    label=f"Descarregar {tabela_exp} (.txt)",
                    data=df_exp.to_csv(index=False, sep="\t"),
                    file_name=f"{tabela_exp}_atbb.txt",
                    mime="text/plain"
                )
        else:
            st.info("Sem registos nesta tabela para exportar.")

        st.divider()
        st.subheader("Importar Registos (com Sobreposição / UPSERT)")
        tabela_imp = st.selectbox("Tabela de destino", ["folhas_diarias", "viaturas", "motoristas"], key="imp_tab")
        conflito_col = {
            "folhas_diarias": "id",
            "viaturas": "licenca",
            "motoristas": "email"
        }[tabela_imp]
        st.caption(f"Chave de sobreposição: **{conflito_col}**.")

        ficheiro_imp = st.file_uploader("Selecionar ficheiro (.xlsx, .csv, .txt)", type=["xlsx", "xls", "csv", "txt"])
        if ficheiro_imp is not None:
            try:
                df_imp = ler_ficheiro_importacao(ficheiro_imp)
                st.dataframe(df_imp.head(20), use_container_width=True)

                if st.button("Importar e Sobrepor Registos", use_container_width=True):
                    payload = limpar_df_para_supabase(df_imp, tabela_imp)
                    if not payload:
                        st.warning("O ficheiro não contém linhas válidas.")
                    else:
                        supabase.table(tabela_imp).upsert(payload, on_conflict=conflito_col).execute()
                        st.session_state.motoristas_mapa = carregar_mapa_motoristas()
                        st.success(f"Importação concluída: {len(payload)} registo(s).")
                        st.rerun()
            except Exception as e:
                st.error(f"Erro ao ler/importar ficheiro: {e}")

    with tab_folhas:
        acao_folha = st.radio("Ação em Folhas Diárias", ["Criar", "Modificar", "Eliminar"], horizontal=True, key="act_folha")

        viaturas_all = supabase.table("viaturas").select("licenca").execute()
        licencas_all = [v["licenca"] for v in viaturas_all.data]
        motoristas_all = supabase.table("motoristas").select("email, nome").execute()
        users_all = [m["email"] for m in motoristas_all.data]

        if acao_folha == "Criar":
            st.subheader("Criar Folha Diária")
            with st.form("form_criar_folha"):
                f_data = st.date_input("Data", value=datetime.date.today())
                f_lic = st.selectbox("Licença", licencas_all if licencas_all else [""])
                f_user = st.selectbox(
                    "Motorista",
                    users_all if users_all else [st.session_state.user_email],
                    format_func=formatar_motorista
                )
                c1, c2 = st.columns(2)
                with c1:
                    f_tax_i = st.number_input("Taxímetro Inicial (€)", value=0.0, step=0.01)
                    f_kms_i = st.number_input("Kms Iniciais", value=0, step=1, format="%d")
                    f_perc = st.number_input("Percentagem (%)", value=35.0, step=0.5)
                    f_lit = st.number_input("Combustível (L)", value=0.0, step=0.01)
                    f_mb = st.number_input("MB (€)", value=0.0, step=0.01)
                with c2:
                    f_tax_f = st.number_input("Taxímetro Final (€)", value=0.0, step=0.01)
                    f_kms_f = st.number_input("Kms Finais", value=0, step=1, format="%d")
                    f_gas = st.number_input("Combustível (€)", value=0.0, step=0.01)
                    f_cred = st.number_input("Créditos (€)", value=0.0, step=0.01)
                f_just_i = st.text_input("Justificação Inicial (opcional)")
                f_just_km = st.text_input("Justificação €/km baixo (opcional)")
                sub_f = st.form_submit_button("Guardar Folha")

                if sub_f:
                    try:
                        tax_ef = max(0.0, f_tax_f - f_tax_i)
                        kms_ef = max(0, f_kms_f - f_kms_i)
                        fat_km = round(tax_ef / kms_ef, 2) if kms_ef > 0 else 0.0
                        v_perc = (tax_ef * f_perc) / 100.0
                        tot_emp = (tax_ef - v_perc) - f_gas - (f_mb + f_cred)

                        supabase.table("folhas_diarias").insert({
                            "data": str(f_data),
                            "turno": "unico",
                            "licenca_viatura": f_lic,
                            "motorista_email": f_user,
                            "taximetro_marcava": f_tax_i,
                            "taximetro_marca": f_tax_f,
                            "kms_marcava": int(f_kms_i),
                            "kms_marca": int(f_kms_f),
                            "percentagem_aplicada": f_perc,
                            "valor_percentagem": v_perc,
                            "combustivel_litros": f_lit,
                            "combustivel_euros": f_gas,
                            "mb": f_mb,
                            "creditos": f_cred,
                            "mb_creditos": f_mb + f_cred,
                            "faturado_por_km": fat_km,
                            "justificacao_km_baixo": f_just_km.strip() or None,
                            "total_empresa": tot_emp,
                            "alteracao_manual": bool(f_just_i.strip()),
                            "justificacao_alteracao": f_just_i.strip() or None
                        }).execute()
                        st.success("Folha criada com sucesso!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro ao criar folha: {e}")

        res_f = supabase.table("folhas_diarias").select("*").order("data", desc=True).order("id", desc=True).execute()
        df_f = pd.DataFrame(res_f.data) if res_f.data else pd.DataFrame()

        if acao_folha == "Modificar":
            st.subheader("Modificar Folha Diária")
            if df_f.empty:
                st.info("Sem folhas registadas.")
            else:
                df_f_view = df_f.copy()
                df_f_view["motorista"] = df_f_view["motorista_email"].apply(formatar_motorista)
                st.dataframe(df_f_view[["id", "data", "licenca_viatura", "motorista", "total_empresa"]], use_container_width=True)
                ids_f = df_f["id"].tolist()
                id_sel = st.selectbox("Selecionar ID da Folha", ids_f, key="mod_fid")
                reg_f = df_f[df_f["id"] == id_sel].iloc[0].to_dict()

                with st.form("form_mod_folha"):
                    m_data = st.date_input("Data", value=datetime.date.fromisoformat(str(reg_f["data"])[:10]))
                    m_lic = st.text_input("Licença", value=str(reg_f.get("licenca_viatura") or ""))
                    m_user = st.text_input("Motorista (código)", value=str(reg_f.get("motorista_email") or ""))
                    c1, c2 = st.columns(2)
                    with c1:
                        m_tax_i = st.number_input("Taxímetro Inicial (€)", value=float(reg_f.get("taximetro_marcava") or 0), step=0.01)
                        m_kms_i = st.number_input("Kms Iniciais", value=int(round(float(reg_f.get("kms_marcava") or 0))), step=1, format="%d")
                        m_perc = st.number_input("Percentagem (%)", value=float(reg_f.get("percentagem_aplicada") or 35), step=0.5)
                        m_lit = st.number_input("Combustível (L)", value=float(reg_f.get("combustivel_litros") or 0), step=0.01)
                        m_mb = st.number_input("MB (€)", value=float(reg_f.get("mb") or 0), step=0.01)
                    with c2:
                        m_tax_f = st.number_input("Taxímetro Final (€)", value=float(reg_f.get("taximetro_marca") or 0), step=0.01)
                        m_kms_f = st.number_input("Kms Finais", value=int(round(float(reg_f.get("kms_marca") or 0))), step=1, format="%d")
                        m_gas = st.number_input("Combustível (€)", value=float(reg_f.get("combustivel_euros") or 0), step=0.01)
                        m_cred = st.number_input("Créditos (€)", value=float(reg_f.get("creditos") or 0), step=0.01)
                    m_just_i = st.text_input("Justificação Inicial", value=str(reg_f.get("justificacao_alteracao") or ""))
                    m_just_km = st.text_input("Justificação €/km baixo", value=str(reg_f.get("justificacao_km_baixo") or ""))

                    if st.form_submit_button("Atualizar Folha"):
                        try:
                            tax_ef = max(0.0, m_tax_f - m_tax_i)
                            kms_ef = max(0, m_kms_f - m_kms_i)
                            fat_km = round(tax_ef / kms_ef, 2) if kms_ef > 0 else 0.0
                            v_perc = (tax_ef * m_perc) / 100.0
                            tot_emp = (tax_ef - v_perc) - m_gas - (m_mb + m_cred)

                            supabase.table("folhas_diarias").update({
                                "data": str(m_data),
                                "turno": str(reg_f.get("turno") or "unico"),
                                "licenca_viatura": m_lic.strip(),
                                "motorista_email": m_user.strip(),
                                "taximetro_marcava": m_tax_i,
                                "taximetro_marca": m_tax_f,
                                "kms_marcava": int(m_kms_i),
                                "kms_marca": int(m_kms_f),
                                "percentagem_aplicada": m_perc,
                                "valor_percentagem": v_perc,
                                "combustivel_litros": m_lit,
                                "combustivel_euros": m_gas,
                                "mb": m_mb,
                                "creditos": m_cred,
                                "mb_creditos": m_mb + m_cred,
                                "faturado_por_km": fat_km,
                                "justificacao_km_baixo": m_just_km.strip() or None,
                                "total_empresa": tot_emp,
                                "alteracao_manual": bool(m_just_i.strip()),
                                "justificacao_alteracao": m_just_i.strip() or None
                            }).eq("id", int(id_sel)).execute()
                            st.success(f"Folha #{id_sel} atualizada!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro ao atualizar folha: {e}")

        if acao_folha == "Eliminar":
            st.subheader("Eliminar Folha Diária")
            if df_f.empty:
                st.info("Sem folhas registadas.")
            else:
                df_f_view = df_f.copy()
                df_f_view["motorista"] = df_f_view["motorista_email"].apply(formatar_motorista)
                st.dataframe(df_f_view[["id", "data", "licenca_viatura", "motorista", "total_empresa"]], use_container_width=True)
                id_del = st.selectbox("Selecionar ID a eliminar", df_f["id"].tolist(), key="del_fid")
                if st.button("Confirmar Eliminação da Folha"):
                    try:
                        supabase.table("folhas_diarias").delete().eq("id", int(id_del)).execute()
                        st.success(f"Folha #{id_del} eliminada!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro ao eliminar folha: {e}")

    with tab_viaturas:
        acao_v = st.radio("Ação em Veículos", ["Criar", "Modificar", "Eliminar"], horizontal=True, key="act_v")

        if acao_v == "Criar":
            st.subheader("Adicionar Licença / Viatura")
            with st.form("form_criar_viatura"):
                v_col1, v_col2 = st.columns(2)
                with v_col1:
                    nova_licenca = st.text_input("Número da Licença (ex: 86)")
                    nova_matricula = st.text_input("Matrícula (ex: AA-00-AA)")
                    nova_marca = st.text_input("Marca")
                    nova_modelo = st.text_input("Modelo")
                with v_col2:
                    nova_data_matricula = st.date_input("Data da Matrícula", value=None)
                    nova_data_extintor = st.date_input("Validade / Próx. Revisão Extintor", value=None)
                    nova_data_inspecao = st.date_input("Validade / Próx. Inspeção", value=None)
                    nova_data_taximetro = st.date_input("Validade / Próx. Revisão Taxímetro", value=None)
                nova_ativa = st.checkbox("Viatura Ativa", value=True)

                if st.form_submit_button("Adicionar Licença"):
                    if not nova_licenca.strip():
                        st.error("O número da licença é obrigatório!")
                    else:
                        try:
                            supabase.table("viaturas").insert({
                                "licenca": nova_licenca.strip(),
                                "matricula": nova_matricula.strip() or None,
                                "data_matricula": str(nova_data_matricula) if nova_data_matricula else None,
                                "marca": nova_marca.strip() or None,
                                "modelo": nova_modelo.strip() or None,
                                "data_revisao_extintor": str(nova_data_extintor) if nova_data_extintor else None,
                                "data_inspecao": str(nova_data_inspecao) if nova_data_inspecao else None,
                                "data_revisao_taximetro": str(nova_data_taximetro) if nova_data_taximetro else None,
                                "ativa": nova_ativa
                            }).execute()
                            st.success(f"Licença '{nova_licenca.strip()}' registada!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro ao registar viatura: {e}")

        res_v = supabase.table("viaturas").select("*").order("licenca", desc=False).execute()
        df_v = pd.DataFrame(res_v.data) if res_v.data else pd.DataFrame()

        if acao_v == "Modificar":
            st.subheader("Modificar Licença / Viatura")
            if df_v.empty:
                st.info("Sem viaturas registadas.")
            else:
                st.dataframe(df_v, use_container_width=True)
                lic_sel = st.selectbox("Selecionar Licença", df_v["licenca"].tolist(), key="mod_vlic")
                reg_v = df_v[df_v["licenca"] == lic_sel].iloc[0].to_dict()

                def parse_dt(val):
                    if not val:
                        return None
                    try:
                        return datetime.date.fromisoformat(str(val)[:10])
                    except ValueError:
                        return None

                with st.form("form_mod_viatura"):
                    v_col1, v_col2 = st.columns(2)
                    with v_col1:
                        m_matricula = st.text_input("Matrícula", value=str(reg_v.get("matricula") or ""))
                        m_marca = st.text_input("Marca", value=str(reg_v.get("marca") or ""))
                        m_modelo = st.text_input("Modelo", value=str(reg_v.get("modelo") or ""))
                        m_ativa = st.checkbox("Viatura Ativa", value=bool(reg_v.get("ativa", True)))
                    with v_col2:
                        m_dt_mat = st.date_input("Data da Matrícula", value=parse_dt(reg_v.get("data_matricula")))
                        m_dt_ext = st.date_input("Validade / Próx. Revisão Extintor", value=parse_dt(reg_v.get("data_revisao_extintor")))
                        m_dt_insp = st.date_input("Validade / Próx. Inspeção", value=parse_dt(reg_v.get("data_inspecao")))
                        m_dt_tax = st.date_input("Validade / Próx. Revisão Taxímetro", value=parse_dt(reg_v.get("data_revisao_taximetro")))

                    if st.form_submit_button("Atualizar Viatura"):
                        try:
                            supabase.table("viaturas").update({
                                "matricula": m_matricula.strip() or None,
                                "data_matricula": str(m_dt_mat) if m_dt_mat else None,
                                "marca": m_marca.strip() or None,
                                "modelo": m_modelo.strip() or None,
                                "data_revisao_extintor": str(m_dt_ext) if m_dt_ext else None,
                                "data_inspecao": str(m_dt_insp) if m_dt_insp else None,
                                "data_revisao_taximetro": str(m_dt_tax) if m_dt_tax else None,
                                "ativa": m_ativa
                            }).eq("licenca", lic_sel).execute()
                            st.success(f"Licença '{lic_sel}' atualizada!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro ao atualizar viatura: {e}")

        if acao_v == "Eliminar":
            st.subheader("Eliminar Licença / Viatura")
            if df_v.empty:
                st.info("Sem viaturas registadas.")
            else:
                st.dataframe(df_v, use_container_width=True)
                lic_del = st.selectbox("Selecionar Licença a eliminar", df_v["licenca"].tolist(), key="del_vlic")
                if st.button("Confirmar Eliminação da Viatura"):
                    try:
                        supabase.table("viaturas").delete().eq("licenca", lic_del).execute()
                        st.success(f"Licença '{lic_del}' eliminada!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro ao eliminar viatura: {e}")

    with tab_motoristas:
        acao_m = st.radio("Ação em Motoristas", ["Criar", "Modificar", "Eliminar"], horizontal=True, key="act_m")

        if acao_m == "Criar":
            st.subheader("Adicionar Motoristas e Percentagens")
            with st.form("form_criar_motorista"):
                novo_user = st.text_input("Utilizador / ID do Motorista (alfanumérico, ex: M01 ou joaosilva)")
                nova_password = st.text_input("Password / PIN (alfanumérico)", type="password")
                novo_nome = st.text_input("Nome")
                nova_perc = st.number_input("Percentagem Padrão (%)", value=35.0, step=0.5)
                is_adm = st.checkbox("É Administrador/Gestão?")

                if st.form_submit_button("Guardar Motorista"):
                    u_clean = novo_user.strip()
                    p_clean = nova_password.strip()
                    if not u_clean or not p_clean:
                        st.error("É obrigatório definir um Utilizador / ID e uma Password!")
                    elif not re.match(r"^[A-Za-z0-9._-]+$", u_clean):
                        st.error("O Utilizador / ID deve ser alfanumérico simples (sem espaços).")
                    elif not re.match(r"^[A-Za-z0-9]+$", p_clean):
                        st.error("A Password deve conter apenas letras e números.")
                    else:
                        try:
                            supabase.table("motoristas").insert({
                                "email": u_clean,
                                "password": p_clean,
                                "nome": novo_nome.strip(),
                                "percentagem": nova_perc,
                                "is_admin": is_adm,
                                "ativo": True
                            }).execute()
                            st.session_state.motoristas_mapa = carregar_mapa_motoristas()
                            st.success(f"Motorista '{u_clean}' criado com sucesso!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro ao criar motorista: {e}")

        res_m = supabase.table("motoristas").select("*").order("email", desc=False).execute()
        df_m = pd.DataFrame(res_m.data) if res_m.data else pd.DataFrame()

        if acao_m == "Modificar":
            st.subheader("Modificar Motorista")
            if df_m.empty:
                st.info("Sem motoristas registados.")
            else:
                st.dataframe(df_m, use_container_width=True)
                user_sel = st.selectbox("Selecionar Utilizador / ID", df_m["email"].tolist(), key="mod_muser")
                reg_m = df_m[df_m["email"] == user_sel].iloc[0].to_dict()

                with st.form("form_mod_motorista"):
                    m_nome = st.text_input("Nome", value=str(reg_m.get("nome") or ""))
                    m_pwd = st.text_input("Password / PIN (alfanumérico)", value=str(reg_m.get("password") or ""))
                    m_perc = st.number_input("Percentagem Padrão (%)", value=float(reg_m.get("percentagem") or 35.0), step=0.5)
                    m_adm = st.checkbox("É Administrador/Gestão?", value=bool(reg_m.get("is_admin", False)))
                    m_ativo = st.checkbox("Ativo", value=bool(reg_m.get("ativo", True)))

                    if st.form_submit_button("Atualizar Motorista"):
                        p_clean = m_pwd.strip()
                        if not re.match(r"^[A-Za-z0-9]+$", p_clean):
                            st.error("A Password deve conter apenas letras e números.")
                        else:
                            try:
                                supabase.table("motoristas").update({
                                    "nome": m_nome.strip(),
                                    "password": p_clean,
                                    "percentagem": m_perc,
                                    "is_admin": m_adm,
                                    "ativo": m_ativo
                                }).eq("email", user_sel).execute()
                                st.session_state.motoristas_mapa = carregar_mapa_motoristas()
                                st.success(f"Motorista '{user_sel}' atualizado!")
                                st.rerun()
                            except Exception as e:
                                st.error(f"Erro ao atualizar motorista: {e}")

        if acao_m == "Eliminar":
            st.subheader("Eliminar Motorista")
            if df_m.empty:
                st.info("Sem motoristas registados.")
            else:
                st.dataframe(df_m, use_container_width=True)
                user_del = st.selectbox("Selecionar Utilizador / ID a eliminar", df_m["email"].tolist(), key="del_muser")
                if user_del == st.session_state.user_email:
                    st.warning("Não é recomendado eliminar o utilizador com que está atualmente ligado.")
                if st.button("Confirmar Eliminação do Motorista"):
                    try:
                        supabase.table("motoristas").delete().eq("email", user_del).execute()
                        st.session_state.motoristas_mapa = carregar_mapa_motoristas()
                        st.success(f"Motorista '{user_del}' eliminado!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro ao eliminar motorista: {e}")
