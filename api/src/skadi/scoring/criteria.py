"""Criteria that depend on what the team thinks and did, and the choice between all of them."""

from skadi.catalog.facts import Facts
from skadi.scoring.blend import blend
from skadi.scoring.place import cheap, fact_score
from skadi.scoring.rules import Attendance, Criterion, Interest, Quality
from skadi.scoring.signals import Subject


def _documents(facts: Facts) -> float:
    """Return the share of the documents that a runner needs."""
    track = next((item.gpx_url for item in facts.distances if item.gpx_url), None)
    links = (facts.regulamento_url, facts.guia_do_atleta_url, track)
    return sum(link is not None for link in links) / len(links)


def _services(facts: Facts) -> float:
    """Return the share of the services that the race announces."""
    offered = (
        facts.has_chip_timing is True,
        facts.logistics.has_showers,
        facts.logistics.has_bag_drop,
        facts.logistics.includes_post_race_meal,
        any(item.aid_stations_count for item in facts.distances),
    )
    return sum(offered) / len(offered)


def _quality(rule: Quality, subject: Subject) -> float | None:
    """Blend the parts that are known, then apply the opinion of the admins."""
    edition, rating = subject.facts.edition_number, subject.opinion.rating
    score = blend(
        (rule.ratings, None if rating is None else (rating - 1) / 4),
        (rule.maturity, None if edition is None else min(edition / rule.mature_after, 1)),
        (rule.documents, _documents(subject.facts)),
        (rule.logistics, _services(subject.facts)),
    )
    return None if score is None else min(max(score + subject.opinion.quality * 0.15, 0), 1)


def _interest(rule: Interest, subject: Subject, clash_days: int) -> float | None:
    """Blend what the team says about the race."""
    return blend(
        (rule.votes, subject.opinion.votes),
        (rule.spacing, 0 if subject.clashes(clash_days) else 1),
        (rule.priority, (subject.opinion.priority + 2) / 4),
        (rule.price, cheap(subject, rule.expensive_eur)),
    )


def _attendance(rule: Attendance, subject: Subject) -> float | None:
    """Count the editions, and average the athletes."""
    years = subject.opinion.attendance
    if not years:
        return 0
    this_year = subject.facts.start_date.year
    worth = {year: rule.recency ** max(this_year - year - 1, 0) for year in years}
    editions = sum(worth.values())
    athletes = sum(count * worth[year] for year, count in years.items()) / editions
    return blend(
        (rule.editions, min(editions / rule.full_editions, 1)),
        (rule.athletes, min(athletes / rule.full_athletes, 1)),
    )


def sub_score(rule: Criterion, subject: Subject, clash_days: int) -> float | None:
    """Score one criterion."""
    match rule:
        case Quality():
            return _quality(rule, subject)
        case Interest():
            return _interest(rule, subject, clash_days)
        case Attendance():
            return _attendance(rule, subject)
        case _:
            return fact_score(rule, subject)
