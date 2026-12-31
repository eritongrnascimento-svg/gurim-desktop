"""Os apps do Gurim que o assistente oferece. Só estes nomes chegam ao apt. O número diz se já vem marcado."""
GRUPOS = (
    ("Dia a dia", (("gurim-files", "Files", 1), ("gurim-terminal", "Terminal", 1), ("gurim-calculadora", "Calculadora", 1), ("gurim-agenda", "Agenda", 1), ("gurim-notes", "Notes", 1))),
    ("Textos", (("gurim-notepad", "NotePad", 1), ("gurim-pdf", "PDF", 1), ("gurim-leitor", "Leitor", 1), ("gurim-emojis", "Emojis", 1), ("gurim-certificados", "Certificados", 0))),
    ("Imagem e som", (("gurim-fotos", "Fotos", 1), ("gurim-player", "Player", 1), ("gurim-camera", "Câmera", 1), ("gurim-captura", "Captura", 1), ("gurim-converter", "Converter", 0))),
    ("Sistema", (("gurim-store", "Store", 1), ("gurim-update", "Update", 1), ("gurim-monitor", "Monitor", 1), ("gurim-discos", "Discos", 1), ("gurim-recovery", "Recovery", 1))),
    ("Aparelhos", (("gurim-gpu", "GPU", 1), ("gurim-smart", "Smart", 1), ("gurim-pendrive", "Pendrive", 1), ("gurim-effects", "Effects", 0), ("gurim-teclado", "Teclado", 0))),
    ("Mais", (("gurim-safe", "Safe", 1), ("gurim-action", "Action", 1), ("gurim-archive", "Archive", 1), ("gurim-jogos", "Jogos", 0), ("gurim-davinci", "DaVinci", 0))),
)
APPS = {p: n for _g, l in GRUPOS for p, n, _m in l}
RECOMENDADOS = {p for _g, l in GRUPOS for p, _n, m in l if m}
