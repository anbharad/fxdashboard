from datetime import datetime,timezone
import pytest
from fxdashboard import swiss_calendar as S

NOW=datetime(2026,12,8,tzinfo=timezone.utc)
TITLE="Swiss Consumer Price Index (CPI)"
DATES="13.02.2026 04.03.2026 02.04.2026 05.05.2026 04.06.2026 02.07.2026 03.08.2026 03.09.2026 01.10.2026 03.11.2026 02.12.2026 05.01.2027".split()
TEXT=f"Publication dates for the {TITLE} in 2026 The CPI press release will be published at 8.30 am on the following dates: CPI for Publication date "+" ".join(f"{m} {d}" for m,d in zip(S.MONTHS,DATES))

def test_schedule_year_rollover():
    rows=S.parse_text(TEXT,TITLE,2026,NOW)
    assert len(rows)==1 and rows[0]["berlin_time"]=="2027-01-05T08:30:00+01:00"
    assert rows[0]["reference_period"]=="2026-12" and rows[0]["status"]=="PROVISIONAL"

def test_missing_time_rejected():
    with pytest.raises(ValueError):S.parse_text(TEXT.replace("8.30","9.30"),TITLE,2026,NOW)

def test_incomplete_or_wrong_year_rejected():
    for text in (TEXT.replace("December 05.01.2027",""),TEXT.replace("05.01.2027","05.01.2026")):
        with pytest.raises(ValueError):S.parse_text(text,TITLE,2026,NOW)

def test_invalid_pdf_rejected():
    with pytest.raises(ValueError):S.parse(b"<html>",TITLE,NOW)
