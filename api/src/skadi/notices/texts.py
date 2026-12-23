"""What each notice says. No text holds personal data, also not the name of a field."""

TEXTS = {
    "race_selected": "{race} está no calendário da equipa. Já te podes inscrever.",
    "approved": "A tua inscrição em {race} foi aprovada pela equipa.",
    "enrolled": "A equipa já te inscreveu em {race}.",
    "confirmed": "A tua inscrição em {race} está confirmada.",
    "cancelled": "A tua inscrição em {race} foi cancelada.",
    "data_requested": "A equipa precisa dos teus dados para te inscrever em {race}.",
    "share_again": "A chave da equipa mudou. Volta a partilhar os teus dados para {race}.",
    "deadline": "O prazo da equipa para {race} está a terminar.",
    "price_rise": "O preço de {race} sobe em breve.",
    "date_changed": "{race} tem uma nova data.",
    "status_changed": "O estado de {race} mudou.",
    "results_published": "Já há resultados de {race}.",
    "result_match": "Encontrámos um resultado teu em {race}. Confirma se está certo.",
    "gpx_added": "Já há percurso GPX de {race}.",
    "guia_added": "Já há guia do atleta de {race}.",
    "regulamento_added": "Já há regulamento de {race}.",
    "race_merged": "{race} foi juntada a outra corrida igual do calendário.",
    "price_tier_updated": "Os preços de {race} mudaram.",
}

# Worth a mail. The others wait in the app.
MAILED = frozenset(
    {
        *("race_selected", "approved", "enrolled", "confirmed", "cancelled"),
        *("data_requested", "share_again", "deadline", "price_rise"),
        *("date_changed", "status_changed", "race_merged"),
    }
)
