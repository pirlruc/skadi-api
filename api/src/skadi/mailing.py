"""Write and deliver the mails about accounts and teams."""

from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session

from skadi.auth.models import MailToken, User
from skadi.catalog.models import Race
from skadi.deps import Context
from skadi.jobs.queue import enqueue
from skadi.mail import Mail
from skadi.notices.models import Notice
from skadi.notices.texts import TEXTS
from skadi.teams.models import Invitation, Team
from skadi.tokens import link_token

_VERIFY = """Olá!

Confirma o teu endereço para entrares na Skadi:

{link}

A ligação é válida durante 48 horas. Se não criaste esta conta, ignora este e-mail.
"""
_RESET = """Olá!

Alguém pediu uma nova palavra-passe para a tua conta. Para a escolheres, abre:

{link}

A ligação é válida durante 1 hora. Se não foste tu, ignora este e-mail.
Isto não altera a frase secreta do teu cofre de dados pessoais. Ninguém a pode repor.
"""
_EXISTS = """Olá!

Alguém tentou criar uma conta com este endereço, mas ela já existe. Podes entrar aqui:

{link}

Se te esqueceste da palavra-passe, pede uma nova nessa página.
"""
_INVITE = """Olá!

Tens um convite para a equipa {team} na Skadi. Para aceitares, abre:

{link}

A ligação é válida durante 14 dias. Se não conheces esta equipa, ignora este e-mail.
"""


_NOTICE = """Olá!

{text}

Vê os detalhes em {link}
"""


def queue_token_mail(db: Session, now: datetime, token: MailToken) -> None:
    """Queue the mail of a verification or a password reset."""
    enqueue(db, now, "mail", {"about": token.purpose, "id": str(token.id)})


def queue_mail(db: Session, now: datetime, about: str, row_id: UUID) -> None:
    """Queue the mail about an invitation or an existing account."""
    enqueue(db, now, "mail", {"about": about, "id": str(row_id)})


def deliver(app: Context, db: Session, payload: dict[str, str]) -> None:
    """Send one queued mail. A row that is gone means there is nothing left to say."""
    mail = _write(app, db, payload["about"], UUID(payload["id"]))
    if mail is not None:
        app.send_mail(mail)


def _write(app: Context, db: Session, about: str, row_id: UUID) -> Mail | None:
    """Build the mail about one row."""
    if about == "invite":
        return _invitation(app, db, row_id)
    if about == "exists":
        return _existing(app, db, row_id)
    if about == "notice":
        return _notice(app, db, row_id)
    token = db.get(MailToken, row_id)
    user = db.get(User, token.user_id) if token else None
    if token is None or user is None or token.expires_at <= app.now():
        return None
    page, subject, text = {
        "verify": ("confirmar", "Confirma o teu endereço", _VERIFY),
        "reset": ("nova-palavra-passe", "Nova palavra-passe", _RESET),
    }[token.purpose]
    return Mail(user.email, subject, text.format(link=_link(app, page, token.purpose, token.id)))


def _existing(app: Context, db: Session, row_id: UUID) -> Mail | None:
    """Build the mail for somebody who signed up twice."""
    user = db.get(User, row_id)
    if user is None:
        return None
    text = _EXISTS.format(link=f"{app.settings.public_url}/entrar")
    return Mail(user.email, "Já tens uma conta na Skadi", text)


def _invitation(app: Context, db: Session, row_id: UUID) -> Mail | None:
    """Build the mail of an invitation."""
    invitation = db.get(Invitation, row_id)
    team = db.get(Team, invitation.team_id) if invitation else None
    if invitation is None or team is None:
        return None
    link = _link(app, "convite", "invite", invitation.id)
    name = " ".join(team.name.split())
    return Mail(invitation.email, f"Convite para {name}", _INVITE.format(team=name, link=link))


def _notice(app: Context, db: Session, row_id: UUID) -> Mail | None:
    """Build the mail of a notice."""
    notice = db.get(Notice, row_id)
    if notice is None:
        return None
    user = db.get_one(User, notice.user_id)
    text = TEXTS[notice.kind].format(race=db.get_one(Race, notice.race_id).facts.name)
    link = f"{app.settings.public_url}/equipas/{notice.team_id}/provas/{notice.race_id}"
    return Mail(user.email, "Novidades da tua equipa", _NOTICE.format(text=text, link=link))


def _link(app: Context, page: str, purpose: str, row_id: UUID) -> str:
    """Return the address of a page. The fragment never reaches a server or its logs."""
    return f"{app.settings.public_url}/{page}#{link_token(app.settings, purpose, row_id)}"
