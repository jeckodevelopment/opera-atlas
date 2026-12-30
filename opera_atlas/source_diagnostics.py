"""Coarse, safe validation stages: never publish raw exception/page text."""


def validation_stage(error: ValueError) -> str:
    """Distinguish why structured validation failed without exposing inputs."""
    message = str(error).casefold()
    checks = (
        ("source_scope_validation_failed", ("unapproved", "invalid access status", "unknown season index",
                                            "invalid season index configuration", "invalid index source")),
        ("production_dates_not_verified", ("showtime", "recital", "recite", "public date", "dated performance",
                                           "date invalid", "weekday", "slot", "time zone", "timezone")),
        ("composer_credit_not_verified", ("composer", "credit", "credited")),
        ("venue_identity_not_verified", ("venue", "theatre identity", "local venue", "municipal identity")),
        ("opera_genre_not_verified", ("genre", "non-operatic", "not an explicit complete public opera",
                                    "opera category")),
        ("calendar_links_not_found", ("links missing", "links unavailable", "candidates unavailable",
                                     "no official detail", "calendar cards missing", "announcement not located")),
        ("calendar_structure_not_recognized", ("structure", "markup", "pagination", "event section",
                                             "html body", "search result identity", "event card", "calendar unverified")),
        ("programme_identity_not_verified", ("heading", "title missing", "year missing", "season identity",
                                            "season year", "programme year", "season heading", "canonical url")),
        ("programme_evidence_incomplete", ("not verified", "unverified", "incomplete", "ambiguous", "disagree")),
    )
    for stage, phrases in checks:
        if any(phrase in message for phrase in phrases):
            return stage
    return "validation_reason_unclassified"
