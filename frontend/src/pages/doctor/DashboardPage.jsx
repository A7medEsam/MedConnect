import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Users,
  Calendar,
  Stethoscope,
  ArrowRight,
  CheckCircle2,
  XCircle,
  GraduationCap,
  BookMarked,
  MessageSquare,
} from 'lucide-react';
import AppLayout from '../../layouts/AppLayout';
import { api } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { useLang } from '../../context/LangContext';
import { useToast } from '../../components/Toast';

export default function DoctorDashboardPage() {
  const { user } = useAuth();
  const { t } = useLang();
  const toast = useToast();

  const [patients, setPatients] = useState([]);
  const [appointments, setAppointments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [schedule, setSchedule] = useState({ weekly_hours: {} });
  const [scheduleSaving, setScheduleSaving] = useState(false);
  const [rescheduleTimes, setRescheduleTimes] = useState({});
  const seenAppointmentStates = useRef(null);

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const [pats, appts, doctorSchedule] = await Promise.all([
          api.listSharedPatients(),
          api.listAppointments(),
          api.getDoctorSchedule(),
        ]);
        if (active) {
          setPatients(pats);
          setAppointments(appts);
          setSchedule(doctorSchedule);
          seenAppointmentStates.current = new Map(
            appts.map((appointment) => [appointment.id, appointment.status])
          );
        }
      } catch (err) {
        if (active) toast.error(err.message);
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (loading) return undefined;

    const pollAppointments = async () => {
      try {
        const latest = await api.listAppointments();
        const previous = seenAppointmentStates.current;
        if (previous) {
          const newlyPending = latest.filter((appointment) =>
            appointment.status === 'pending'
            && previous.get(appointment.id) !== 'pending'
          );
          newlyPending.forEach((appointment) => {
            toast.info(`${t.dashboard.newAppointmentRequest}: ${appointment.patient_name}`);
            if ('Notification' in window && Notification.permission === 'granted') {
              new Notification(t.dashboard.newAppointmentRequest, {
                body: `${appointment.patient_name} — ${formatAppointmentDate(appointment.scheduled_at)}`,
              });
            }
          });
        }
        seenAppointmentStates.current = new Map(
          latest.map((appointment) => [appointment.id, appointment.status])
        );
        setAppointments(latest);
      } catch (err) {
        toast.error(err.message);
      }
    };

    const intervalId = window.setInterval(pollAppointments, 30000);
    return () => window.clearInterval(intervalId);
  }, [loading, t.dashboard.newAppointmentRequest, schedule.timezone]);

  const formatAppointmentDate = (value) =>
    new Intl.DateTimeFormat(undefined, {
      dateStyle: 'medium',
      timeStyle: 'short',
      timeZone: schedule.timezone || 'Asia/Riyadh',
    }).format(new Date(value));

  const updateStatus = async (id, status) => {
    try {
      const updated = await api.updateAppointment(id, { status });
      setAppointments((prev) => prev.map((a) => (a.id === id ? updated : a)));
      toast.success(t.care.appointmentStatuses[status] || status);
    } catch (err) {
      toast.error(err.message);
    }
  };

  const saveSchedule = async (event) => {
    event.preventDefault();
    setScheduleSaving(true);
    try {
      const updated = await api.updateDoctorSchedule(schedule);
      setSchedule(updated);
      toast.success(t.dashboard.scheduleSaved);
    } catch (err) {
      toast.error(err.message);
    } finally {
      setScheduleSaving(false);
    }
  };

  const enableNotifications = async () => {
    if (!('Notification' in window)) {
      toast.error(t.dashboard.notificationsUnavailable);
      return;
    }
    try {
      const permission = await Notification.requestPermission();
      if (permission === 'granted') {
        toast.success(t.dashboard.notificationsEnabled);
      } else {
        toast.info(t.dashboard.notificationsDenied);
      }
    } catch (err) {
      toast.error(err.message);
    }
  };

  const updateWorkingDay = (day, patch) => {
    const weeklyHours = { ...schedule.weekly_hours };
    const current = weeklyHours[day];
    if (patch.enabled === false) {
      delete weeklyHours[day];
    } else {
      weeklyHours[day] = {
        start: current?.start || '09:00',
        end: current?.end || '17:00',
        ...patch,
      };
      delete weeklyHours[day].enabled;
    }
    setSchedule({ ...schedule, weekly_hours: weeklyHours });
  };

  const proposeReschedule = async (appointmentId) => {
    const scheduledAt = rescheduleTimes[appointmentId];
    if (!scheduledAt) {
      toast.error(t.dashboard.selectRescheduleTime);
      return;
    }
    try {
      const updated = await api.updateAppointment(appointmentId, { scheduled_at: scheduledAt });
      setAppointments((prev) => prev.map((appointment) =>
        appointment.id === appointmentId ? updated : appointment
      ));
      setRescheduleTimes((prev) => ({ ...prev, [appointmentId]: '' }));
      toast.success(t.dashboard.rescheduleProposed);
    } catch (err) {
      toast.error(err.message);
    }
  };

  if (loading) {
    return (
      <AppLayout>
        <div className="flex justify-center py-20">
          <div className="spinner" />
        </div>
      </AppLayout>
    );
  }

  return (
    <AppLayout>
      <div className="space-y-6">
        <div className="gradient-primary rounded-2xl p-6 sm:p-8 text-white shadow-sm">
          <h1 className="text-2xl sm:text-3xl font-bold">
            {t.dashboard.hello}, {user?.full_name}
          </h1>
          <p className="text-primary-50 mt-1.5 text-sm sm:text-base max-w-2xl">
            {t.dashboard.doctorSubtitle}
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          <div className="card p-5 flex items-center gap-4">
            <div className="w-12 h-12 rounded-xl bg-teal-50 text-teal-700 flex items-center justify-center">
              <Users className="w-6 h-6" />
            </div>
            <div>
              <p className="text-2xl font-bold text-slate-900">{patients.length}</p>
              <p className="text-sm text-slate-500">{t.dashboard.sharedPatientsCount}</p>
            </div>
          </div>

          <div className="card p-5 flex items-center gap-4">
            <div className="w-12 h-12 rounded-xl bg-sky-50 text-sky-700 flex items-center justify-center">
              <Calendar className="w-6 h-6" />
            </div>
            <div>
              <p className="text-2xl font-bold text-slate-900">{appointments.length}</p>
              <p className="text-sm text-slate-500">{t.dashboard.totalAppointmentsCount}</p>
            </div>
          </div>

          <Link
            to="/doctor/profile"
            className="card card-hover p-5 flex items-center justify-between"
          >
            <div className="flex items-center gap-3">
              <div className="w-12 h-12 rounded-xl bg-indigo-50 text-indigo-700 flex items-center justify-center">
                <Stethoscope className="w-6 h-6" />
              </div>
              <span className="font-semibold text-slate-800">
                {t.dashboard.openDoctorProfile}
              </span>
            </div>
            <ArrowRight className="w-5 h-5 text-slate-400 rtl:rotate-180" />
          </Link>
        </div>

        {/* Restored Clinical Tools Quick Access */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <Link
            to="/doctor/mentor"
            className="card card-hover p-4 flex items-center gap-3"
          >
            <GraduationCap className="w-6 h-6 text-primary-600 shrink-0" />
            <span className="text-sm font-semibold text-slate-800">
              {t.dashboard.openMentorAction}
            </span>
          </Link>
          <Link
            to="/doctor/references"
            className="card card-hover p-4 flex items-center gap-3"
          >
            <BookMarked className="w-6 h-6 text-sky-600 shrink-0" />
            <span className="text-sm font-semibold text-slate-800">
              {t.dashboard.openRefsAction}
            </span>
          </Link>
          <Link
            to="/doctor/forum"
            className="card card-hover p-4 flex items-center gap-3"
          >
            <MessageSquare className="w-6 h-6 text-indigo-600 shrink-0" />
            <span className="text-sm font-semibold text-slate-800">
              {t.dashboard.openForumAction}
            </span>
          </Link>
        </div>

        <div className="card space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                {t.dashboard.scheduleTitle}
              </h2>
              <p className="text-xs text-slate-500 mt-1">
                {t.dashboard.scheduleDescription} ({schedule.timezone || 'Asia/Riyadh'} · {schedule.slot_minutes || 30} {t.dashboard.minutesPerSlot})
              </p>
            </div>
            <button type="button" className="btn-secondary text-sm" onClick={enableNotifications}>
              {t.dashboard.enableNotifications}
            </button>
          </div>
          <form onSubmit={saveSchedule} className="space-y-3">
            {t.dashboard.weekdays.map((weekday, day) => {
              const hours = schedule.weekly_hours[day];
              return (
                <div key={day} className="flex flex-wrap items-center gap-3">
                  <label className="flex items-center gap-2 w-32 text-sm text-slate-700">
                    <input
                      type="checkbox"
                      checked={Boolean(hours)}
                      onChange={(event) => updateWorkingDay(day, { enabled: event.target.checked })}
                    />
                    {weekday}
                  </label>
                  {hours && (
                    <>
                      <input
                        type="time"
                        required
                        value={hours.start}
                        onChange={(event) => updateWorkingDay(day, { start: event.target.value })}
                        className="input-field max-w-36"
                        aria-label={`${weekday} ${t.dashboard.workdayStart}`}
                      />
                      <span className="text-xs text-slate-500">{t.dashboard.to}</span>
                      <input
                        type="time"
                        required
                        value={hours.end}
                        onChange={(event) => updateWorkingDay(day, { end: event.target.value })}
                        className="input-field max-w-36"
                        aria-label={`${weekday} ${t.dashboard.workdayEnd}`}
                      />
                    </>
                  )}
                </div>
              );
            })}
            <button type="submit" className="btn-primary" disabled={scheduleSaving}>
              {scheduleSaving ? t.common.saving : t.dashboard.saveSchedule}
            </button>
          </form>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Shared Patients Summary */}
          <div className="card space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-slate-900">
                {t.doctor.patientsTitle}
              </h2>
              <Link
                to="/doctor/patients"
                className="text-xs font-medium text-primary-600 hover:text-primary-700"
              >
                {t.common.viewAll}
              </Link>
            </div>
            {patients.length === 0 ? (
              <p className="text-sm text-slate-500 py-4">{t.doctor.noPatients}</p>
            ) : (
              <div className="space-y-2.5">
                {patients.slice(0, 5).map((p) => (
                  <Link
                    key={p.id}
                    to={`/doctor/patients/${p.id}`}
                    className="flex items-center justify-between p-3.5 rounded-xl bg-slate-50 border border-slate-200 hover:border-primary-400 transition-colors"
                  >
                    <div>
                      <p className="font-semibold text-sm text-slate-900">
                        {p.full_name}
                      </p>
                      <p className="text-xs text-slate-500">
                        {p.conditions_count} {t.dashboard.conditionsCount} •{' '}
                        {p.reports_count} {t.dashboard.reportsCount}
                      </p>
                    </div>
                    <span className="text-xs font-medium text-primary-600">
                      {t.doctor.viewRecord}
                    </span>
                  </Link>
                ))}
              </div>
            )}
          </div>

          {/* Appointments */}
          <div className="card space-y-4">
            <h2 className="text-base font-semibold text-slate-900">
              {t.dashboard.upcomingAppointments}
              {appointments.filter((appointment) => appointment.status === 'pending').length > 0 && (
                <span className="ms-2 rounded-full bg-amber-100 px-2 py-0.5 text-xs text-amber-800">
                  {appointments.filter((appointment) => appointment.status === 'pending').length} {t.dashboard.pendingRequests}
                </span>
              )}
            </h2>
            {appointments.length === 0 ? (
              <p className="text-sm text-slate-500 py-4">
                {t.dashboard.noAppointmentsYet}
              </p>
            ) : (
              <div className="space-y-2.5">
                {appointments.map((appt) => (
                  <div
                    key={appt.id}
                    className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-2"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <p className="font-semibold text-sm text-slate-900">
                          {appt.patient_name}
                        </p>
                        <p className="text-xs text-slate-500">
                          {formatAppointmentDate(appt.scheduled_at)} • {appt.appointment_type}
                        </p>
                      </div>
                      <span className="px-2.5 py-0.5 rounded-full text-xs font-medium bg-primary-100 text-primary-800">
                        {t.care.appointmentStatuses[appt.status] || appt.status}
                      </span>
                    </div>
                    {appt.proposed_scheduled_at && (
                      <p className="text-xs text-amber-700">
                        {t.care.proposedTime}: {formatAppointmentDate(appt.proposed_scheduled_at)}
                      </p>
                    )}
                    {appt.notes && (
                      <p className="text-xs text-slate-600">
                        {t.common.notes}: {appt.notes}
                      </p>
                    )}

                    {['pending', 'scheduled'].includes(appt.status) && (
                      <div className="flex gap-2">
                        <button
                          type="button"
                          onClick={() => updateStatus(appt.id, 'confirmed')}
                          className="text-xs px-2.5 py-1 rounded bg-emerald-600 text-white hover:bg-emerald-700 inline-flex items-center gap-1"
                        >
                          <CheckCircle2 className="w-3.5 h-3.5" />
                          <span>{t.care.confirmVisit}</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => updateStatus(appt.id, 'rejected')}
                          className="text-xs px-2.5 py-1 rounded bg-rose-100 text-rose-700 hover:bg-rose-200 inline-flex items-center gap-1"
                        >
                          <XCircle className="w-3.5 h-3.5" />
                          <span>{t.dashboard.rejectAppointment}</span>
                        </button>
                      </div>
                    )}
                    {['pending', 'scheduled', 'confirmed'].includes(appt.status) && (
                      <div className="flex flex-wrap items-center gap-2">
                        <input
                          type="datetime-local"
                          value={rescheduleTimes[appt.id] || ''}
                          onChange={(event) => setRescheduleTimes((prev) => ({
                            ...prev,
                            [appt.id]: event.target.value,
                          }))}
                          className="input-field max-w-64 text-xs"
                          aria-label={t.dashboard.proposeNewTime}
                        />
                        <button
                          type="button"
                          onClick={() => proposeReschedule(appt.id)}
                          className="text-xs px-2.5 py-1 rounded bg-amber-100 text-amber-800 hover:bg-amber-200"
                        >
                          {t.dashboard.proposeNewTime}
                        </button>
                      </div>
                    )}
                    {appt.status === 'confirmed' && (
                      <button
                        type="button"
                        onClick={() => updateStatus(appt.id, 'completed')}
                        className="text-xs px-2.5 py-1 rounded bg-sky-600 text-white hover:bg-sky-700 inline-flex items-center gap-1"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        <span>{t.care.completeVisit}</span>
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </AppLayout>
  );
}
