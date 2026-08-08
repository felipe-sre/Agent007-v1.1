import os
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.lib import colors


def gerar_pdf_curriculo(
    perfil_base: dict, 
    analise_ia: dict, 
    output_filename: str = "curriculo_otimizado.pdf", 
    design_config: dict = None
) -> str:
    """
    Gera um PDF otimizado para ATS alinhado ao padrão v1.1.
    Lê o perfil dinâmico cadastrado via Telegram/Supabase e aplica a customização
    gerada pela IA.
    """
    design_config = design_config or {}
    cor_primaria_hex = design_config.get("cor_primaria", "#000000")
    
    # Garantia de criação de diretório caso seja fornecido um caminho relativo
    pasta_destino = os.path.dirname(output_filename)
    if pasta_destino:
        os.makedirs(pasta_destino, exist_ok=True)

    doc = SimpleDocTemplate(
        output_filename,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )
    story = []
    styles = getSampleStyleSheet()

    # Estilos de Texto Otimizados para ATS
    title_style = ParagraphStyle(
        'TitleStyle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=14,
        leading=16,
        alignment=TA_CENTER,
        textColor=colors.HexColor('#000000'),
        spaceAfter=3
    )

    contact_style = ParagraphStyle(
        'ContactStyle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=11,
        alignment=TA_CENTER,
        textColor=colors.HexColor('#333333'),
        spaceAfter=10
    )

    section_style = ParagraphStyle(
        'SectionStyle',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=11,
        leading=13,
        textColor=colors.HexColor(cor_primaria_hex),
        spaceBefore=10,
        spaceAfter=4,
        keepWithNext=True
    )

    body_style = ParagraphStyle(
        'BodyStyle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=12,
        alignment=TA_JUSTIFY,
        textColor=colors.HexColor('#1A1A1A'),
        spaceAfter=3
    )

    bullet_style = ParagraphStyle(
        'BulletStyle',
        parent=body_style,
        leftIndent=12,
        firstLineIndent=-8,
        spaceAfter=2
    )

    # 1. Cabeçalho (Nome e Contato)
    nome = perfil_base.get("nome", "CANDIDATO").upper()
    
    # Suporte tanto à string única de contato v1.1 quanto ao dicionário antigo
    if perfil_base.get("contato_str"):
        info_contato = perfil_base.get("contato_str")
    else:
        c = perfil_base.get("contato", {})
        partes_contato = [
            perfil_base.get("localizacao"),
            c.get("phone"),
            c.get("email"),
            c.get("linkedin")
        ]
        info_contato = " | ".join([p for p in partes_contato if p])

    story.append(Paragraph(f"<b>{nome}</b>", title_style))
    story.append(Paragraph(info_contato, contact_style))

    # 2. Perfil Profissional
    story.append(Paragraph("PERFIL PROFISSIONAL", section_style))
    resumo_texto = analise_ia.get("resumo_adaptado") or perfil_base.get("resumo_profissional", "")
    story.append(Paragraph(resumo_texto, body_style))
    story.append(Spacer(1, 4))

    # 3. Experiência Profissional
    experiencias = perfil_base.get("experiencias", [])
    if experiencias:
        story.append(Paragraph("EXPERIÊNCIA PROFISSIONAL", section_style))
        for exp in experiencias:
            if isinstance(exp, str):
                # Suporte para entrada de texto multilinhas enviada via Telegram
                linhas = exp.strip().split("\n")
                for i, linha in enumerate(linhas):
                    linha_clean = linha.strip()
                    if not linha_clean:
                        continue
                    if i == 0:
                        story.append(Paragraph(f"<b>{linha_clean}</b>", body_style))
                    else:
                        prefixo = "• " if not linha_clean.startswith("•") else ""
                        story.append(Paragraph(f"{prefixo}{linha_clean}", bullet_style))
            elif isinstance(exp, dict):
                header_exp = f"<b>{exp.get('empresa', '')}</b> - {exp.get('cargo', '')} ({exp.get('periodo', '')})"
                story.append(Paragraph(header_exp, body_style))
                for item in exp.get("detalhes", []):
                    story.append(Paragraph(f"• {item}", bullet_style))
            story.append(Spacer(1, 4))

    # 4. Certificações
    certificacoes = perfil_base.get("certificacoes", [])
    if certificacoes:
        story.append(Paragraph("CERTIFICAÇÕES", section_style))
        if isinstance(certificacoes, list):
            cert_text = " &nbsp;&nbsp;&nbsp;&nbsp; ".join(certificacoes)
        else:
            cert_text = str(certificacoes)
        story.append(Paragraph(cert_text, body_style))
        story.append(Spacer(1, 4))

    # 5. Projetos Técnicos Destacados
    projetos = perfil_base.get("projetos_tecnicos", [])
    if projetos:
        story.append(Paragraph("PROJETOS TÉCNICOS DESTACADOS", section_style))
        for proj in projetos:
            if isinstance(proj, dict):
                titulo = proj.get("titulo", "Projeto")
                topicos = proj.get("topicos", [])
                story.append(Paragraph(f"<b>Projeto: {titulo}</b>", body_style))
                for t in topicos:
                    story.append(Paragraph(f"• {t}", bullet_style))
            elif isinstance(proj, str):
                story.append(Paragraph(f"• {proj}", bullet_style))
            story.append(Spacer(1, 3))

    # 6. Formação Acadêmica
    formacao = perfil_base.get("formacao", [])
    if formacao:
        story.append(Paragraph("FORMAÇÃO ACADÊMICA", section_style))
        for item in formacao:
            if isinstance(item, str):
                story.append(Paragraph(f"• {item}", body_style))
            elif isinstance(item, dict):
                f_str = f"• <b>{item.get('curso')}</b> - {item.get('instituicao')} ({item.get('conclusao', '')})"
                story.append(Paragraph(f_str, body_style))
        story.append(Spacer(1, 4))

    # 7. Habilidades Técnicas
    hab_dict = perfil_base.get("habilidades_tecnicas", {})
    if hab_dict:
        story.append(Paragraph("HABILIDADES TÉCNICAS", section_style))
        if isinstance(hab_dict, dict):
            for cat, skills in hab_dict.items():
                if isinstance(skills, list):
                    skills_str = ", ".join(skills)
                else:
                    skills_str = str(skills)
                story.append(Paragraph(f"• <b>{cat}:</b> {skills_str}", body_style))
        elif isinstance(hab_dict, list):
            story.append(Paragraph(", ".join(hab_dict), body_style))
        story.append(Spacer(1, 4))

    # 8. Idiomas e Competências Comportamentais
    idiomas_str = perfil_base.get("idiomas_str", "")
    soft_skills = perfil_base.get("soft_skills", [])

    if idiomas_str or soft_skills:
        story.append(Paragraph("IDIOMAS E COMPETÊNCIAS", section_style))
        if idiomas_str:
            story.append(Paragraph(f"<b>Idiomas:</b> {idiomas_str}", body_style))
        if soft_skills:
            if isinstance(soft_skills, list):
                skills_fmt = ", ".join(soft_skills)
            else:
                skills_fmt = str(soft_skills)
            story.append(Paragraph(f"<b>Competências Comportamentais:</b> {skills_fmt}", body_style))

    doc.build(story)
    return output_filename


# Alias de compatibilidade com versões anteriores
generate_resume_pdf = gerar_pdf_curriculo