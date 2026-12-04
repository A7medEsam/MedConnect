import json
from datetime import date, datetime, time, timedelta, timezone
from typing import Dict, Iterable, List, Optional, Tuple
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app import models
from app.datetime_utils import utc_now

SLOT_MINUTES = 30
SLOT_DURATION = timedelta(minutes=SLOT_MINUTES)
ACTIVE_STATUSES = ("pending", "scheduled", "confirmed", "reschedule_pending")
DEFAULT_WEEKLY_HOURS = {
    day: {"start": "09:00", "end": "17:00"}
    for day in range(5)
}

_LOCATION_TIMEZONES = {
    "riyadh": "Asia/Riyadh",
    "jeddah": "Asia/Riyadh",
    "dammam": "Asia/Riyadh",
    "mecca": "Asia/Riyadh",
    "makkah": "Asia/Riyadh",
    "madinah": "Asia/Riyadh",
    "medina": "Asia/Riyadh",
    "khobar": "Asia/Riyadh",
    "al khobar": "Asia/Riyadh",
    "abu dhabi": "Asia/Dubai",
    "dubai": "Asia/Dubai",
    "sharjah": "Asia/Dubai",
    "ajman": "Asia/Dubai",
    "sana'a": "Asia/Aden",
    "sanaa": "Asia/Aden",
    "sana’a": "Asia/Aden",
    "aden": "Asia/Aden",
    "taiz": "Asia/Aden",
    "ibb": "Asia/Aden",
    "al hudaydah": "Asia/Aden",
    "cairo": "Africa/Cairo",
    "alexandria": "Africa/Cairo",
    "giza": "Africa/Cairo",
    "amman": "Asia/Amman",
    "irbid": "Asia/Amman",
    "zarqa": "Asia/Amman",
    "muscat": "Asia/Muscat",
    "salalah": "Asia/Muscat",
    "sohar": "Asia/Muscat",
    "doha": "Asia/Qatar",
    "al rayyan": "Asia/Qatar",
    "kuwait city": "Asia/Kuwait",
    "hawalli": "Asia/Kuwait",
    "manama": "Asia/Bahrain",
    "riffa": "Asia/Bahrain",
    "baghdad": "Asia/Baghdad",
    "basra": "Asia/Baghdad",
    "erbil": "Asia/Baghdad",
    "beirut": "Asia/Beirut",
    "tripoli (lebanon)": "Asia/Beirut",
    "ramallah": "Asia/Gaza",
    "gaza": "Asia/Gaza",
    "hebron": "Asia/Gaza",
    "damascus": "Asia/Damascus",
    "aleppo": "Asia/Damascus",
    "homs": "Asia/Damascus",
    "tehran": "Asia/Tehran",
    "isfahan": "Asia/Tehran",
    "shiraz": "Asia/Tehran",
    "istanbul": "Europe/Istanbul",
    "ankara": "Europe/Istanbul",
    "izmir": "Europe/Istanbul",
}


class SlotConflictError(ValueError):
    pass


class InvalidWorkingTimeError(ValueError):
    pass


def _location_key(value: Optional[str]) -> str:
    return (value or "").strip().lower().replace("’", "'")


def timezone_for_location(location: Optional[str]) -> str:
    return _LOCATION_TIMEZONES.get(_location_key(location), "Asia/Riyadh")


def timezone_for_doctor(db: Session, doctor_id: int) -> str:
    profile = (
        db.query(models.DoctorProfile)
        .filter(models.DoctorProfile.user_id == doctor_id)
        .first()
    )
    return timezone_for_location(profile.location if profile else None)


def get_weekly_hours(db: Session, doctor_id: int) -> Dict[int, Dict[str, str]]:
    schedule = (
        db.query(models.DoctorSchedule)
        .filter(models.DoctorSchedule.doctor_id == doctor_id)
        .first()
    )
    if not schedule:
        return {day: hours.copy() for day, hours in DEFAULT_WEEKLY_HOURS.items()}

    decoded = json.loads(schedule.weekly_hours)
    return {int(day): window for day, window in decoded.items()}


def parse_requested_datetime(value: str, timezone_name: str) -> datetime:
    try:
        requested = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise InvalidWorkingTimeError("Invalid scheduled_at datetime format.") from exc

    zone = ZoneInfo(timezone_name)
    if requested.tzinfo is None:
        local = requested.replace(tzinfo=zone, fold=0)
        round_trip = local.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None)
        if round_trip != requested:
            raise InvalidWorkingTimeError("The selected local time does not exist.")
        requested = local

    return requested.astimezone(timezone.utc).replace(tzinfo=None)


def utc_iso(value: datetime) -> str:
    aware = value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
    return aware.isoformat().replace("+00:00", "Z")


def _minutes(value: str) -> int:
    parsed = time.fromisoformat(value)
    return parsed.hour * 60 + parsed.minute


def slot_fits_working_hours(
    scheduled_at_utc: datetime,
    weekly_hours: Dict[int, Dict[str, str]],
    timezone_name: str,
) -> bool:
    zone = ZoneInfo(timezone_name)
    local_start = scheduled_at_utc.replace(tzinfo=timezone.utc).astimezone(zone)
    window = weekly_hours.get(local_start.weekday())
    if not window:
        return False

    start_minute = local_start.hour * 60 + local_start.minute
    window_start = _minutes(window["start"])
    window_end = _minutes(window["end"])
    return (
        local_start.second == 0
        and local_start.microsecond == 0
        and start_minute >= window_start
        and (start_minute - window_start) % SLOT_MINUTES == 0
        and start_minute + SLOT_MINUTES <= window_end
    )


def busy_starts_for_doctor(
    db: Session,
    doctor_id: int,
    exclude_appointment_id: Optional[int] = None,
) -> List[datetime]:
    query = db.query(models.Appointment).filter(
        models.Appointment.doctor_id == doctor_id,
        models.Appointment.status.in_(ACTIVE_STATUSES),
    )
    if exclude_appointment_id is not None:
        query = query.filter(models.Appointment.id != exclude_appointment_id)

    busy = []
    for appointment in query.all():
        busy.append(appointment.scheduled_at)
        if appointment.proposed_scheduled_at is not None:
            busy.append(appointment.proposed_scheduled_at)

    hold_query = db.query(models.AppointmentSlotHold).filter(
        models.AppointmentSlotHold.doctor_id == doctor_id
    )
    if exclude_appointment_id is not None:
        hold_query = hold_query.filter(
            models.AppointmentSlotHold.appointment_id != exclude_appointment_id
        )
    busy.extend(hold.scheduled_at for hold in hold_query.all())
    return busy


def slot_conflicts(scheduled_at_utc: datetime, busy_starts: Iterable[datetime]) -> bool:
    slot_end = scheduled_at_utc + SLOT_DURATION
    return any(
        scheduled_at_utc < busy_start + SLOT_DURATION
        and busy_start < slot_end
        for busy_start in busy_starts
    )


def ensure_slot_available(
    scheduled_at_utc: datetime,
    weekly_hours: Dict[int, Dict[str, str]],
    timezone_name: str,
    busy_starts: Iterable[datetime],
) -> None:
    if scheduled_at_utc <= utc_now():
        raise InvalidWorkingTimeError("Appointments must be scheduled in the future.")
    if not slot_fits_working_hours(scheduled_at_utc, weekly_hours, timezone_name):
        raise InvalidWorkingTimeError(
            "The requested time is outside the doctor's working hours or slot grid."
        )
    if slot_conflicts(scheduled_at_utc, busy_starts):
        raise SlotConflictError("That appointment slot is no longer available.")


def available_slots(
    db: Session,
    doctor_id: int,
    selected_date: date,
) -> Tuple[str, List[Dict[str, str]]]:
    timezone_name = timezone_for_doctor(db, doctor_id)
    zone = ZoneInfo(timezone_name)
    weekly_hours = get_weekly_hours(db, doctor_id)
    busy_starts = busy_starts_for_doctor(db, doctor_id)
    windows = weekly_hours.get(selected_date.weekday())
    if not windows:
        return timezone_name, []

    start_minute = _minutes(windows["start"])
    end_minute = _minutes(windows["end"])
    result = []
    for minute in range(start_minute, end_minute - SLOT_MINUTES + 1, SLOT_MINUTES):
        local_naive = datetime.combine(selected_date, time(minute // 60, minute % 60))
        local_candidate = local_naive.replace(tzinfo=zone, fold=0)
        round_trip = (
            local_candidate.astimezone(timezone.utc)
            .astimezone(zone)
            .replace(tzinfo=None)
        )
        if round_trip != local_naive:
            continue
        utc_candidate = local_candidate.astimezone(timezone.utc).replace(tzinfo=None)
        if utc_candidate <= utc_now() or slot_conflicts(utc_candidate, busy_starts):
            continue
        result.append({
            "scheduled_at": utc_iso(utc_candidate),
            "local_time": local_naive.strftime("%H:%M"),
        })
    return timezone_name, result


def reserve_slot(
    db: Session,
    doctor_id: int,
    appointment_id: int,
    scheduled_at: datetime,
) -> None:
    db.add(models.AppointmentSlotHold(
        doctor_id=doctor_id,
        appointment_id=appointment_id,
        scheduled_at=scheduled_at,
    ))
    db.flush()


def release_slot_holds(
    db: Session,
    appointment_id: int,
    scheduled_at: Optional[datetime] = None,
) -> None:
    query = db.query(models.AppointmentSlotHold).filter(
        models.AppointmentSlotHold.appointment_id == appointment_id
    )
    if scheduled_at is not None:
        query = query.filter(models.AppointmentSlotHold.scheduled_at == scheduled_at)
    query.delete(synchronize_session=False)
