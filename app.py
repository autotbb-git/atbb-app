import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
from supabase import create_client, Client
import datetime
import re
from io import BytesIO

# --- CONFIGURAÇÃO DO SUPABASE ---
SUPABASE_URL = "https://pglljnfbiiobttpoqbid.supabase.co"
SUPABASE_KEY = "sb_publishable_Cxj_DgUMUp70WU8S2Tt3dA_mEH_y-iG"

@st.cache_resource
def init_supabase() -> Client:
    return create_client(SUPABASE_URL, SUPABASE_KEY)

supabase = init_supabase()

# --- FUNÇÃO PARA GERAR TALÃO 58MM ---
def mostrar_talao(data_j, turno, licenca, user_id, tax_i, tax_f, tax_ef, kms_i, kms_f, kms_ef, fat_km, perc, v_perc, resto, v_gas, v_mb, v_cred, tot_emp):
    st.subheader("Talão para Impressora Térmica (58mm)")
    texto_talao = f"""==============================
      AUTO TÁXIS B&B
==============================
Data: {data_j} | Turno: {turno}
Viatura: {licenca}
Motorista: {user_id}
------------------------------
Tax. Inicial : {tax_i:.2f} €
Tax. Final   : {tax_f:.2f} €
Efectuado    : {tax_ef:.2f} €
------------------------------
Kms Iniciais : {kms_i:.0f}
Kms Finais   : {kms_f:.0f}
Kms Percor.  : {kms_ef:.0f}
Fatur./Km    : {fat_km:.2f} €/km
------------------------------
Soma Taxim.  : {tax_ef:.2f} €
Perc. ({perc:.2f}%) : -{v_perc:.2f} €
Resto        : {resto:.2f} €
Gasóleo      : -{v_gas:.2f} €
Multibanco   : -{v_mb:.2f} €
Créditos     : -{v_cred:.2f} €
------------------------------
TOTAL ENVEL. : {tot_emp:.2f} €
=============================="""
    st.code(texto_talao)

    talao_html = f"""
    <script>
    function imprimirTalao() {{
        var janela = window.open('', '', 'width=300,height=600');
        janela.document.write('<html><head><title>Talão ATBB</title>');
        janela.document.write('<style>');
        janela.document.write('@page {{ size: 58mm auto; margin: 0; }}');
        janela.document.write('body {{ font-family: monospace; font-size: 12px; width: 58mm; margin: 0; padding: 4px; white-space: pre; }}');
        janela.document.write('</style></head><body>');
        janela.document.write(`{texto_talao}`);
        janela.document.write('</body></html>');
        janela.document.close();
        janela.focus();
        setTimeout(function() {{ janela.print(); janela.close(); }}, 250);
    }}
    </script>
    <button onclick="imprimirTalao()" style="
        background-color: #0068c9;
        color: white;
        border: none;
        padding: 10px 18px;
        font-size: 15px;
        border-radius: 6px;
        cursor: pointer;
        width: 100%;
    ">
        🖨️ Imprimir Talão (58mm)
    </button>
    """
    components.html(talao_html, height=60)

# --- ESTILO E DADOS DO MANUAL (ATBB) ---
st.set_page_config(page_title="ATBB - Registo de Jornada", layout="centered")
st.title("Auto Táxis Barros e Barbosa")
st.caption("Sistema de Gestão de Folhas Diárias")

# --- AUTENTICAÇÃO COM UTILIZADOR/ID E PASSWORD ---
if "user_email" not in st.session_state:
    st.session_state.user_email = None
if "is_admin" not in st.session_state:
    st.session_state.is_admin = False

if not st.session_state.user_email:
    st.subheader("Login Motorista / Gestão")
    user_id = st.text_input("Utilizador / ID do Motorista")
    senha = st.text_input("Password / PIN", type="password")
    
    if st.button("Entrar"):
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
                    st.session_state.user_email = user_clean
                    st.session_state.is_admin = reg_m.get("is_admin", False)
                    st.session_state.percentagem = reg_m.get("percentagem", 35)
                    st.rerun()
                else:
                    st.error("Password incorreta.")
            else:
                st.error("Utilizador / ID não encontrado. Contacte a gestão.")
    st.stop()

# --- MENU PRINCIPAL ---
st.sidebar.write(f"Conectado como: **{st.session_state.user_email}**")
if st.sidebar.button("Sair"):
    st.session_state.user_email = None
    st.rerun()

opcao = st.sidebar.radio("Navegação", ["Folha Diária", "Histórico Pessoal", "Área de Gestão"])

# --- 1. PREENCHIMENTO / CONSULTA DA FOLHA DIÁRIA ---
if opcao == "Folha Diária":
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
    
    data_jornada = st.date_input(
        "Data da Jornada",
        value=None
    )
    
    if not licenca_sel or not data_jornada:
        st.info("Por favor, selecione a **Licença da Viatura** e a **Data da Jornada** para carregar os dados.")
        st.stop()

    data_str = str(data_jornada)

    # Verificar se JÁ EXISTEM folhas para esta Licença + Data (suporta múltiplos turnos)
    res_existentes = supabase.table("folhas_diarias")\
        .select("*")\
        .eq("licenca_viatura", licenca_sel)\
        .eq("data", data_str)\
        .order("id", desc=False)\
        .execute()

    modo_acao = "➕ Registar Novo Turno"
    reg_consultar = None

    if res_existentes.data:
        opcoes_dia = ["➕ Registar Novo Turno"] + [
            f"👁️ Consultar #{r['id']} | Turno: {r.get('turno', 'unico')} ({r.get('motorista_email', '')})"
            for r in res_existentes.data
        ]
        st.info(f"Existem **{len(res_existentes.data)}** registo(s) gravado(s) para a licença **{licenca_sel}** em **{data_str}**.")
        escolha_dia = st.radio("O que pretende fazer?", opcoes_dia, horizontal=False)
        if escolha_dia != "➕ Registar Novo Turno":
            idx = opcoes_dia.index(escolha_dia) - 1
            reg_consultar = res_existentes.data[idx]
            modo_acao = "consultar"

    # --- MODO CONSULTA (APENAS LEITURA) ---
    if modo_acao == "consultar" and reg_consultar is not None:
        reg = reg_consultar
        st.caption(f"A visualizar registo **#{reg['id']}** — Turno: **{reg.get('turno', 'unico')}** — Motorista: **{reg.get('motorista_email', '')}** (apenas leitura).")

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
        turno_reg = str(reg.get("turno", "unico"))

        st.subheader("Valores do Taxímetro & Quilometragem (Apenas Leitura)")
        col1, col2 = st.columns(2)
        with col1:
            st.number_input("Taxímetro MARCAVA (Inicial)", value=tax_i, disabled=True, key="ro_tax_i")
            st.number_input("Kms do Carro MARCAVA (Inicial)", value=kms_i, step=1, format="%d", disabled=True, key="ro_kms_i")
        with col2:
            st.number_input("Taxímetro MARCA (Final)", value=tax_f, disabled=True, key="ro_tax_f")
            st.number_input("Kms do Carro MARCA (Final)", value=kms_f, step=1, format="%d", disabled=True, key="ro_kms_f")

        if reg.get("justificacao_alteracao"):
            st.text_area("Justificação (Alteração dos valores iniciais)", value=reg["justificacao_alteracao"], disabled=True, key="ro_just_i")

        st.write(f"**Taxímetro Efectuado:** {tax_ef:.2f} €")
        st.write(f"**Kms Efectuados:** {kms_ef:.0f} km")
        st.write(f"**Valor Faturado por Km:** {fat_km:.2f} € / km")

        if reg.get("justificacao_km_baixo"):
            st.text_area("Justificação (Faturação por km abaixo de 0,70 €)", value=reg["justificacao_km_baixo"], disabled=True, key="ro_just_km")

        st.subheader("Deduções e Abastecimento (Apenas Leitura)")
        st.number_input("Percentagem Motorista (%) — Apenas informativo", value=perc, disabled=True, key="ro_perc")
        st.number_input("Litros Combustível", value=litros, disabled=True, key="ro_lit")
        st.number_input("Valor Combustível (€)", value=v_gas, disabled=True, key="ro_gas")

        col_mb, col_cred = st.columns(2)
        with col_mb:
            st.number_input("Total Multibanco (MB) (€)", value=v_mb, disabled=True, key="ro_mb")
        with col_cred:
            st.number_input("Total Créditos (€)", value=v_cred, disabled=True, key="ro_cred")

        st.markdown(f"### **TOTAL ENVELOPE (Empresa): {tot_emp:.2f} €**")

        mostrar_talao(data_str, turno_reg, licenca_sel, reg.get("motorista_email", ""), tax_i, tax_f, tax_ef, kms_i, kms_f, kms_ef, fat_km, perc, v_perc, resto, v_gas, v_mb, v_cred, tot_emp)
        st.stop()

    # --- MODO NOVO TURNO: Procurar anterior (incluindo turno anterior do mesmo dia) e posterior ---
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

    turno_sel = st.selectbox("Turno", ["unico", "manha", "tarde", "noite"], index=0)

    if reg_ant:
        st.caption(f"Registo anterior encontrado em **{reg_ant['data']}** (Turno: {reg_ant.get('turno', 'unico')} | Kms finais: {int(round(float(reg_ant['kms_marca'])))} | Taxímetro final: {float(reg_ant['taximetro_marca']):.2f} €)")
    if reg_post:
        st.caption(f"Registo posterior encontrado em **{reg_post['data']}** (Turno: {reg_post.get('turno', 'unico')} | Kms iniciais: {int(round(float(reg_post['kms_marcava'])))} | Taxímetro inicial: {float(reg_post['taximetro_marcava']):.2f} €)")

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
            placeholder="Insira o valor inicial",
            disabled=iniciais_bloqueados
        )
        kms_inicial = st.number_input(
            "Kms do Carro MARCAVA (Inicial)",
            value=ult_kms,
            step=1,
            format="%d",
            placeholder="Insira os kms iniciais",
            disabled=iniciais_bloqueados
        )
        
    with col2:
        tax_final = st.number_input(
            "Taxímetro MARCA (Final)",
            value=None,
            placeholder="Insira o valor final"
        )
        kms_final = st.number_input(
            "Kms do Carro MARCA (Final)",
            value=None,
            step=1,
            format="%d",
            placeholder="Insira os kms finais"
        )
        
    if alterar_iniciais:
        justificacao = st.text_area("Justificação obrigatória para alteração dos dados iniciais:")
    
    tax_efectuado = max(0.0, tax_final - tax_inicial) if (tax_final is not None and tax_inicial is not None) else 0.0
    kms_efectuado = max(0, kms_final - kms_inicial) if (kms_final is not None and kms_inicial is not None) else 0
    
    faturado_por_km = (tax_efectuado / kms_efectuado) if kms_efectuado > 0 else 0.0

    # --- ALERTAS CRONOLÓGICOS DE KMS ---
    erro_kms_anterior = False
    erro_kms_posterior = False

    if kms_inicial is not None and reg_ant is not None:
        kms_ant_final = int(round(float(reg_ant["kms_marca"])))
        if kms_inicial < kms_ant_final:
            erro_kms_anterior = True
            st.error(f"Atenção: Os Kms Iniciais ({kms_inicial:.0f}) são inferiores aos Kms Finais do registo anterior em {reg_ant['data']} ({kms_ant_final:.0f})!")

    if kms_final is not None and reg_post is not None:
        kms_post_inicial = int(round(float(reg_post["kms_marcava"])))
        if kms_final > kms_post_inicial:
            erro_kms_posterior = True
            st.error(f"Atenção: Os Kms Finais ({kms_final:.0f}) são superiores aos Kms Iniciais do registo posterior em {reg_post['data']} ({kms_post_inicial:.0f})!")
    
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
    st.number_input(
        "Percentagem Motorista (%) — Apenas informativo",
        value=perc_motorista,
        disabled=True
    )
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
        st.error(f"Atenção: O total de MB + Créditos ({total_mb_creditos:.2f} €) é superior à faturação diária ({tax_efectuado:.2f} €)!")
    elif tax_efectuado == 0 and total_mb_creditos > 0:
        st.error(f"Atenção: O total de MB + Créditos ({total_mb_creditos:.2f} €) é superior à faturação diária (0.00 €)!")
    
    total_empresa = resto - valor_gas - total_mb_creditos
    
    st.markdown(f"### **TOTAL ENVELOPE (Empresa): {total_empresa:.2f} €**")
    
    if st.button("Gravar Folha Diária"):
        if tax_inicial is None or kms_inicial is None or tax_final is None or kms_final is None:
            st.error("É obrigatório preencher os valores Iniciais e Finais de Taxímetro e Kms!")
        elif erro_kms_anterior or erro_kms_posterior:
            st.error("Não é possível gravar devido a inconsistência nos quilómetros face aos registos anteriores ou posteriores.")
        elif kms_final < kms_inicial:
            st.error("Os Kms Finais não podem ser inferiores aos Kms Iniciais!")
        elif alterar_iniciais and not justificacao.strip():
            st.error("É obrigatório indicar uma justificação para alterar os valores iniciais!")
        elif alerta_km_baixo and not justificacao_km_baixo.strip():
            st.error("É obrigatório preencher a justificação para faturação por km abaixo de 0,70 €!")
        else:
            nova_folha = {
                "data": data_str,
                "turno": turno_sel,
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
            st.success("Folha gravada com sucesso!")
            mostrar_talao(data_str, turno_sel, licenca_sel, st.session_state.user_email, tax_inicial, tax_final, tax_efectuado, kms_inicial, kms_final, kms_efectuado, faturado_por_km, perc_motorista, valor_perc, resto, valor_gas, valor_mb, valor_creditos, total_empresa)

# --- 2. HISTÓRICO DO MOTORISTA ---
elif opcao == "Histórico Pessoal":
    st.header("Histórico de Registos")
    res = supabase.table("folhas_diarias")\
        .select("*")\
        .eq("motorista_email", st.session_state.user_email)\
        .order("data", desc=True)\
        .order("id", desc=True)\
        .execute()
    
    if res.data:
        df = pd.DataFrame(res.data)
        colunas_ver = [
            "data", "turno", "licenca_viatura", "taximetro_efectuado",
            "kms_efectuado", "faturado_por_km", "mb", "creditos", "total_empresa"
        ]
        colunas_existentes = [c for c in colunas_ver if c in df.columns]
        st.dataframe(df[colunas_existentes])
    else:
        st.info("Sem registos guardados.")

# --- 3. ÁREA EXCLUSIVA DE GESTÃO (ADMIN) ---
elif opcao == "Área de Gestão":
    if not st.session_state.is_admin:
        st.error("Acesso restrito apenas à gestão.")
        st.stop()
        
    st.header("Painel de Controlo da Gestão")
    
    tab1, tab2, tab3 = st.tabs(["Exportar Dados", "Gestão de Frotas/Motoristas", "Editar Registos"])
    
    with tab1:
        st.subheader("Exportar Relatórios (TXT / XLS)")
        res_all = supabase.table("folhas_diarias").select("*").execute()
        if res_all.data:
            df_all = pd.DataFrame(res_all.data)
            
            output = BytesIO()
            with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
                df_all.to_excel(writer, sheet_name='Folhas', index=False)
            
            st.download_button(
                label="Descarregar Relatório Excel (.xlsx)",
                data=output.getvalue(),
                file_name="relatorio_atbb.xlsx",
                mime="application/vnd.ms-excel"
            )
            
            st.download_button(
                label="Descarregar Relatório em Texto (.txt)",
                data=df_all.to_csv(index=False, sep="\t"),
                file_name="relatorio_atbb.txt",
                mime="text/plain"
            )

    with tab2:
        st.subheader("Adicionar Motoristas e Percentagens")
        novo_user = st.text_input("Utilizador / ID do Motorista (alfanumérico, ex: M01 ou joaosilva)")
        nova_password = st.text_input("Password / PIN (alfanumérico)", type="password")
        novo_nome = st.text_input("Nome")
        nova_perc = st.number_input("Percentagem Padrão (%)", value=35.0)
        is_adm = st.checkbox("É Administrador/Gestão?")
        
        if st.button("Guardar Motorista"):
            u_clean = novo_user.strip()
            p_clean = nova_password.strip()
            if not u_clean or not p_clean:
                st.error("É obrigatório definir um Utilizador / ID e uma Password!")
            elif not re.match(r"^[A-Za-z0-9._-]+$", u_clean):
                st.error("O Utilizador / ID deve ser alfanumérico simples (sem espaços).")
            elif not re.match(r"^[A-Za-z0-9]+$", p_clean):
                st.error("A Password deve conter apenas letras e números.")
            else:
                supabase.table("motoristas").insert({
                    "email": u_clean,
                    "password": p_clean,
                    "nome": novo_nome.strip(),
                    "percentagem": nova_perc,
                    "is_admin": is_adm,
                    "ativo": True
                }).execute()
                st.success(f"Motorista '{u_clean}' criado com sucesso!")

        st.divider()
        st.subheader("Adicionar Licença/Viatura")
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

        if st.button("Adicionar Licença"):
            if not nova_licenca.strip():
                st.error("O número da licença é obrigatório!")
            else:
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
                st.success(f"Licença '{nova_licenca.strip()}' registada com sucesso!")

    with tab3:
        st.subheader("Editar/Eliminar Registos na Base de Dados")
        res_edit = supabase.table("folhas_diarias").select("*").order("data", desc=True).order("id", desc=True).execute()
        if res_edit.data:
            df_edit = pd.DataFrame(res_edit.data)
            st.dataframe(df_edit)
            
            id_eliminar = st.number_input("ID do registo a eliminar", step=1, value=0)
            if st.button("Eliminar Registo"):
                supabase.table("folhas_diarias").delete().eq("id", id_eliminar).execute()
                st.success(f"Registo {id_eliminar} eliminado com sucesso!")
                st.rerun()
