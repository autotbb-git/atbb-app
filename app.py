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
    
    st.subheader("Valores do Taxímetro & Quilometragem")
    
    alterar_iniciais = st.checkbox("Corrigir/Alterar valores iniciais recuperados?")
    justificacao = ""
    
    col1, col2 = st.columns(2)
    with col1:
        tax_inicial = st.number_input(
            "Taxímetro MARCAVA (Inicial)",
            value=float(ult_taximetro),
            disabled=not alterar_iniciais
        )
        kms_inicial = st.number_input(
            "Kms do Carro MARCAVA (Inicial)",
            value=float(ult_kms),
            disabled=not alterar_iniciais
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
            placeholder="Insira os kms finais"
        )
        
    if alterar_iniciais:
        justificacao = st.text_area("Justificação obrigatória para alteração dos dados iniciais:")
    
    tax_efectuado = max(0.0, (tax_final or 0.0) - tax_inicial) if tax_final is not None else 0.0
    kms_efectuado = max(0.0, (kms_final or 0.0) - kms_inicial) if kms_final is not None else 0.0
    
    st.write(f"**Taxímetro Efectuado:** {tax_efectuado:.2f} €")
    st.write(f"**Kms Efectuados:** {kms_efectuado:.1f} km")
    
    st.subheader("Deduções e Abastecimento")
    perc_motorista = st.number_input("Percentagem Motorista (%)", value=float(st.session_state.percentagem))
    valor_perc = (tax_efectuado * perc_motorista) / 100.0
    resto = tax_efectuado - valor_perc
    
    litros_gas = st.number_input("Litros Combustível", value=0.0)
    valor_gas = st.number_input("Valor Combustível (€)", value=0.0)
    mb_creditos = st.number_input("Total MB / Créditos (€)", value=0.0)
    
    total_empresa = resto - valor_gas - mb_creditos
    
    st.markdown(f"### **TOTAL ENVELOPE (Empresa): {total_empresa:.2f} €**")
    
    if st.button("Gravar Folha Diária"):
        if tax_final is None or kms_final is None:
            st.error("É obrigatório preencher o Taxímetro Final e os Kms Finais!")
        elif alterar_iniciais and not justificacao.strip():
            st.error("É obrigatório indicar uma justificação para alterar os valores iniciais!")
        else:
            nova_folha = {
                "data": str(data_jornada),
                "motorista_email": st.session_state.user_email,
                "licenca_viatura": licenca_sel,
                "taximetro_marcava": tax_inicial,
                "taximetro_marca": tax_final,
                "kms_marcava": kms_inicial,
                "kms_marca": kms_final,
                "percentagem_aplicada": perc_motorista,
                "valor_percentagem": valor_perc,
                "combustivel_litros": litros_gas,
                "combustivel_euros": valor_gas,
                "mb_creditos": mb_creditos,
                "total_empresa": total_empresa,
                "alteracao_manual": alterar_iniciais,
                "justificacao_alteracao": justificacao
            }
            supabase.table("folhas_diarias").insert(nova_folha).execute()
            st.success("Folha gravada com sucesso!")
            
            st.subheader("Talão para Impressora Térmica (58mm)")
            texto_talao = f"""==============================
      AUTO TÁXIS B&B
==============================
Data: {data_jornada}
Viatura: {licenca_sel}
Motorista: {st.session_state.user_email}
------------------------------
Tax. Inicial : {tax_inicial}
Tax. Final   : {tax_final}
Efectuado    : {tax_efectuado:.2f} €
------------------------------
Kms Iniciais : {kms_inicial}
Kms Finais   : {kms_final}
Kms Percor.  : {kms_efectuado:.1f}
------------------------------
Soma Taxim.  : {tax_efectuado:.2f} €
Perc. ({perc_motorista}%) : -{valor_perc:.2f} €
Resto        : {resto:.2f} €
Gasóleo      : -{valor_gas:.2f} €
MB/Créditos  : -{mb_creditos:.2f} €
------------------------------
TOTAL ENVEL. : {total_empresa:.2f} €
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

# --- 2. HISTÓRICO DO MOTORISTA ---
elif opcao == "Histórico Pessoal":
    st.header("Histórico de Registos")
    res = supabase.table("folhas_diarias")\
        .select("*")\
        .eq("motorista_email", st.session_state.user_email)\
        .order("data", desc=True)\
        .execute()
    
    if res.data:
        df = pd.DataFrame(res.data)
        st.dataframe(df[["data", "licenca_viatura", "taximetro_efectuado", "kms_efectuado", "total_empresa"]])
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
            
            from io import BytesIO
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
        novo_email = st.text_input("Email do Novo Motorista")
        novo_nome = st.text_input("Nome")
        nova_perc = st.number_input("Percentagem Padrão (%)", value=35.0)
        is_adm = st.checkbox("É Administrador/Gestão?")
        
        if st.button("Guardar Motorista"):
            supabase.table("motoristas").insert({
                "email": novo_email,
                "nome": novo_nome,
                "percentagem": nova_perc,
                "is_admin": is_adm
            }).execute()
            st.success("Motorista criado!")

        st.divider()
        st.subheader("Adicionar Licença/Viatura")
        nova_licenca = st.text_input("Número da Licença (ex: 86)")
        if st.button("Adicionar Licença"):
            supabase.table("viaturas").insert({"licenca": nova_licenca}).execute()
            st.success("Licença registada!")

    with tab3:
        st.subheader("Editar/Eliminar Registos na Base de Dados")
        res_edit = supabase.table("folhas_diarias").select("*").execute()
        if res_edit.data:
            df_edit = pd.DataFrame(res_edit.data)
            st.dataframe(df_edit)
            
            id_eliminar = st.number_input("ID do registo a eliminar", step=1, value=0)
            if st.button("Eliminar Registo"):
                supabase.table("folhas_diarias").delete().eq("id", id_eliminar).execute()
                st.success(f"Registo {id_eliminar} eliminado com sucesso!")
                st.rerun()
