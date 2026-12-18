from src.appointment_notifications import (
    AppointmentNotification,
    SuppressionList,
    choose_notifications,
)


def test_opted_out_patient_is_excluded_from_the_batch():
    requests = [
        AppointmentNotification("appt-1", "+15550101", "Your appointment is tomorrow."),
        AppointmentNotification("appt-2", "+15550102", "Your appointment is tomorrow."),
    ]

    allowed, decision = choose_notifications(requests, SuppressionList({"+15550101"}))

    assert [item.appointment_id for item in allowed] == ["appt-2"]
    assert decision == type(decision)(status="ready", sent=("appt-2",), suppressed=("appt-1",))

