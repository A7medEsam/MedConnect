import json
from datetime import date
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models, schemas
from app.auth import get_current_user, require_role
from app.database import get_db
from app.datetime_utils import utc_now
from app.services.appointment_service import (
    ACTIVE_STATUSES,
    SLOT_MINUTES,
    SlotConflictError,
    InvalidWorkingTimeError,
    available_slots,
    busy_starts_for_doctor,
    ensure_slot_available,
    get_weekly_hours,
    parse_requested_datetime,
    release_slot_holds,
    reserve_slot,
    slot_fits_working_hours,
    timezone_for_doctor,
    timezone_for_location,
    utc_iso,
)

router = APIRouter(prefix="/api/appointments", tags=["appointments"])


def _serialize_appointment(db: Session, appt: models.Appointment) -> Dict[str, Any]:
    patient = db.query(models.User).filter(models.User.id == appt.patient_id).first()
    doctor = db.query(models.User).filter(models.User.id == appt.doctor_id).first()
    doc_profile = (
        db.query(models.DoctorProfile)
        .filter(models.DoctorProfile.user_id == appt.doctor_id)
        .first()
    )
    return {
        "id": appt.id,
        "patient_id": appt.patient_id,
        "patient_name": patient.full_name if patient else "Unknown Patient",
        "doctor_id": appt.doctor_id,
        "doctor_name": doctor.full_name if doctor else "Unknown Doctor",
        "doctor_specialty": doc_profile.specialty if doc_profile else None,
        "doctor_timezone": timezone_for_location(doc_profile.location if doc_profile else None),
        "scheduled_at": utc_iso(appt.scheduled_at),
        "proposed_scheduled_at": (
            utc_iso(appt.proposed_scheduled_at)
            if appt.proposed_scheduled_at is not None
            else None
        ),
        "appointment_type": appt.appointment_type,
        "status": appt.status,
        "notes": appt.notes,
        "consultation_fee": appt.consultation_fee or (doc_profile.consultation_fee if doc_profile else "150 SAR"),
        "payment_method": appt.payment_method or "clinic",
        "payment_status": appt.payment_status or "pay_at_clinic",
        "created_at": appt.created_at,
    }


@router.get("")
def list_appointments(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    query = db.query(models.Appointment)
    if current_user.role == "doctor":
        query = query.filter(models.Appointment.doctor_id == current_user.id)
    else:
        query = query.filter(models.Appointment.patient_id == current_user.id)

    appts = query.order_by(models.Appointment.scheduled_at.asc()).all()
    return [_serialize_appointment(db, a) for a in appts]


@router.get("/schedule")
def get_doctor_schedule(
    current_user: models.User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return {
        "weekly_hours": get_weekly_hours(db, current_user.id),
        "timezone": timezone_for_doctor(db, current_user.id),
        "slot_minutes": SLOT_MINUTES,
    }


@router.put("/schedule")
def update_doctor_schedule(
    payload: schemas.DoctorScheduleUpdate,
    current_user: models.User = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    weekly_hours = {
        day: window.model_dump()
        for day, window in payload.weekly_hours.items()
    }
    timezone_name = timezone_for_doctor(db, current_user.id)
    active_appointments = (
        db.query(models.Appointment)
        .filter(
            models.Appointment.doctor_id == current_user.id,
            models.Appointment.status.in_(ACTIVE_STATUSES),
            models.Appointment.scheduled_at > utc_now(),
        )
        .all()
    )
    for appointment in active_appointments:
        if not slot_fits_working_hours(
            appointment.scheduled_at, weekly_hours, timezone_name
        ):
            raise HTTPException(
                status_code=409,
                detail="Working hours cannot exclude an active appointment.",
            )
        if appointment.proposed_scheduled_at and not slot_fits_working_hours(
            appointment.proposed_scheduled_at, weekly_hours, timezone_name
        ):
            raise HTTPException(
                status_code=409,
                detail="Working hours cannot exclude a proposed appointment time.",
            )

    schedule = (
        db.query(models.DoctorSchedule)
        .filter(models.DoctorSchedule.doctor_id == current_user.id)
        .first()
    )
    serialized_hours = json.dumps(
        {str(day): hours for day, hours in weekly_hours.items()},
        sort_keys=True,
    )
    if schedule:
        schedule.weekly_hours = serialized_hours
    else:
        schedule = models.DoctorSchedule(
            doctor_id=current_user.id,
            weekly_hours=serialized_hours,
        )
        db.add(schedule)
    db.commit()
    return {
        "weekly_hours": weekly_hours,
        "timezone": timezone_name,
        "slot_minutes": SLOT_MINUTES,
    }


@router.get("/availability/{doctor_id}")
def get_doctor_availability(
    doctor_id: int,
    selected_date: date = Query(..., alias="date"),
    current_user: models.User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    doctor = (
        db.query(models.User)
        .filter(models.User.id == doctor_id, models.User.role == "doctor")
        .first()
    )
    if not doctor:
        raise HTTPException(status_code=404, detail="Selected doctor was not found.")

    timezone_name, slots = available_slots(db, doctor_id, selected_date)
    return {
        "date": selected_date.isoformat(),
        "timezone": timezone_name,
        "slot_minutes": SLOT_MINUTES,
        "slots": slots,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_appointment(
    payload: schemas.AppointmentCreate,
    current_user: models.User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    doctor = (
        db.query(models.User)
        .filter(models.User.id == payload.doctor_id, models.User.role == "doctor")
        .first()
    )
    if not doctor:
        raise HTTPException(status_code=404, detail="Selected doctor was not found.")

    timezone_name = timezone_for_doctor(db, doctor.id)
    try:
        scheduled_dt = parse_requested_datetime(payload.scheduled_at, timezone_name)
    except InvalidWorkingTimeError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    weekly_hours = get_weekly_hours(db, doctor.id)
    try:
        ensure_slot_available(
            scheduled_dt,
            weekly_hours,
            timezone_name,
            busy_starts_for_doctor(db, doctor.id),
        )
    except SlotConflictError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except InvalidWorkingTimeError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    doc_profile = (
        db.query(models.DoctorProfile)
        .filter(models.DoctorProfile.user_id == doctor.id)
        .first()
    )
    payment_method = payload.payment_method if payload.payment_method in {"clinic", "card_sim", "paypal_sim"} else "clinic"
    payment_status = "pay_at_clinic" if payment_method == "clinic" else "simulated_demo_only"

    appt = models.Appointment(
        patient_id=current_user.id,
        doctor_id=doctor.id,
        scheduled_at=scheduled_dt,
        appointment_type=payload.appointment_type,
        status="pending",
        notes=payload.notes,
        consultation_fee=doc_profile.consultation_fee if doc_profile else "150 SAR",
        payment_method=payment_method,
        payment_status=payment_status,
    )
    db.add(appt)
    try:
        db.flush()
        reserve_slot(db, doctor.id, appt.id, scheduled_dt)
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="That appointment slot was just booked. Please choose another time.",
        ) from error
    db.refresh(appt)
    return _serialize_appointment(db, appt)


@router.put("/{appointment_id}")
def update_appointment(
    appointment_id: int,
    payload: schemas.AppointmentUpdate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    appt = db.query(models.Appointment).filter(models.Appointment.id == appointment_id).first()
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found.")

    if current_user.id not in {appt.patient_id, appt.doctor_id}:
        raise HTTPException(status_code=403, detail="Access denied.")

    if payload.scheduled_at is not None:
        if current_user.role != "doctor":
            raise HTTPException(status_code=403, detail="Only the doctor may propose a new time.")
        if payload.status is not None:
            raise HTTPException(
                status_code=400,
                detail="A reschedule proposal cannot be combined with a status change.",
            )
        if appt.status not in {"pending", "scheduled", "confirmed"}:
            raise HTTPException(
                status_code=409,
                detail="This appointment cannot be rescheduled in its current state.",
            )

        timezone_name = timezone_for_doctor(db, appt.doctor_id)
        try:
            proposed_at = parse_requested_datetime(payload.scheduled_at, timezone_name)
        except InvalidWorkingTimeError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        if proposed_at == appt.scheduled_at:
            raise HTTPException(status_code=422, detail="Choose a different appointment time.")

        try:
            ensure_slot_available(
                proposed_at,
                get_weekly_hours(db, appt.doctor_id),
                timezone_name,
                busy_starts_for_doctor(
                    db,
                    appt.doctor_id,
                    exclude_appointment_id=appt.id,
                ),
            )
        except SlotConflictError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        except InvalidWorkingTimeError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error

        appt.reschedule_previous_status = appt.status
        appt.proposed_scheduled_at = proposed_at
        appt.status = "reschedule_pending"
        try:
            reserve_slot(db, appt.doctor_id, appt.id, proposed_at)
            db.commit()
        except IntegrityError as error:
            db.rollback()
            raise HTTPException(
                status_code=409,
                detail="That proposed slot was just booked. Please choose another time.",
            ) from error
        db.refresh(appt)
        return _serialize_appointment(db, appt)

    if payload.status is not None:
        if current_user.role == "patient":
            if payload.status != "cancelled" or appt.status not in ACTIVE_STATUSES:
                raise HTTPException(
                    status_code=403,
                    detail="Patients may only cancel active appointments.",
                )
            appt.status = "cancelled"
            appt.proposed_scheduled_at = None
            appt.reschedule_previous_status = None
            release_slot_holds(db, appt.id)
        elif current_user.role == "doctor":
            transitions = {
                "confirmed": {"pending", "scheduled"},
                "rejected": {"pending", "scheduled"},
                "completed": {"confirmed"},
                "cancelled": set(ACTIVE_STATUSES),
            }
            if payload.status not in transitions:
                raise HTTPException(status_code=400, detail="Invalid appointment status.")
            if appt.status not in transitions[payload.status]:
                raise HTTPException(
                    status_code=409,
                    detail=f"Appointment cannot transition from {appt.status} to {payload.status}.",
                )
            appt.status = payload.status
            if payload.status in {"rejected", "cancelled", "completed"}:
                appt.proposed_scheduled_at = None
                appt.reschedule_previous_status = None
                release_slot_holds(db, appt.id)
        else:
            raise HTTPException(status_code=403, detail="Access denied.")

    if payload.notes is not None:
        appt.notes = payload.notes

    db.commit()
    db.refresh(appt)
    return _serialize_appointment(db, appt)


@router.post("/{appointment_id}/reschedule-response")
def respond_to_reschedule(
    appointment_id: int,
    payload: schemas.AppointmentRescheduleResponse,
    current_user: models.User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    appt = (
        db.query(models.Appointment)
        .filter(models.Appointment.id == appointment_id)
        .first()
    )
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    if appt.patient_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied.")
    if appt.status != "reschedule_pending" or appt.proposed_scheduled_at is None:
        raise HTTPException(status_code=409, detail="No reschedule proposal is awaiting a response.")

    proposed_at = appt.proposed_scheduled_at
    if payload.accept:
        release_slot_holds(db, appt.id)
        appt.scheduled_at = proposed_at
        appt.status = "confirmed"
        appt.proposed_scheduled_at = None
        appt.reschedule_previous_status = None
        try:
            db.flush()
            reserve_slot(db, appt.doctor_id, appt.id, proposed_at)
            db.commit()
        except IntegrityError as error:
            db.rollback()
            raise HTTPException(
                status_code=409,
                detail="That proposed slot is no longer available.",
            ) from error
    else:
        release_slot_holds(db, appt.id, proposed_at)
        appt.status = appt.reschedule_previous_status or "pending"
        appt.proposed_scheduled_at = None
        appt.reschedule_previous_status = None
        db.commit()

    db.refresh(appt)
    return _serialize_appointment(db, appt)


@router.delete("/{appointment_id}")
def delete_appointment(
    appointment_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    appt = db.query(models.Appointment).filter(models.Appointment.id == appointment_id).first()
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    if current_user.id not in {appt.patient_id, appt.doctor_id}:
        raise HTTPException(status_code=403, detail="Access denied.")

    release_slot_holds(db, appt.id)
    db.delete(appt)
    db.commit()
    return {"deleted": True, "id": appointment_id}
