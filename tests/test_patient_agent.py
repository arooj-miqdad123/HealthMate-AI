"""Unit tests for the Patient Information Agent."""

from agents.patient_agent import PatientInformationAgent


def test_valid_patient_information():
    agent = PatientInformationAgent()
    result = agent.process(
        age=22,
        symptoms="Fever and headache",
        duration="2 days",
        additional_information="Feeling tired",
    )

    assert result.valid is True
    assert result.errors == []
    assert result.to_dict() == {
        "age": 22,
        "symptoms": ["fever", "headache"],
        "duration": "2 days",
        "additional_information": "Feeling tired",
        "valid": True,
    }


def test_missing_age():
    agent = PatientInformationAgent()
    result = agent.process(age=None, symptoms="Mild headache", duration="1 day")

    assert result.valid is False
    assert result.age is None
    assert "age" in result.missing_fields
    assert any("age" in err.lower() for err in result.errors)


def test_invalid_age_out_of_range_and_non_numeric():
    agent = PatientInformationAgent()

    negative = agent.process(age=-5, symptoms="Cough", duration="1 day")
    assert negative.valid is False

    too_old = agent.process(age=150, symptoms="Cough", duration="1 day")
    assert too_old.valid is False

    text_age = agent.process(age="twenty", symptoms="Cough", duration="1 day")
    assert text_age.valid is False

    bool_age = agent.process(age=True, symptoms="Cough", duration="1 day")
    assert bool_age.valid is False


def test_empty_symptoms():
    agent = PatientInformationAgent()

    empty = agent.process(age=30, symptoms="   ", duration="2 days")
    assert empty.valid is False
    assert "symptoms" in empty.missing_fields

    punctuation_only = agent.process(age=30, symptoms=",,, ...", duration="2 days")
    assert punctuation_only.valid is False


def test_missing_duration():
    agent = PatientInformationAgent()
    result = agent.process(age=30, symptoms="Headache", duration="")

    assert result.valid is False
    assert "duration" in result.missing_fields
    assert any("duration" in err.lower() or "how long" in err.lower() for err in result.errors)


def test_optional_additional_information_is_not_invented():
    agent = PatientInformationAgent()
    result = agent.process(
        age=22,
        symptoms="Mild headache, tiredness, mild headache",
        duration="1 day",
        additional_information=None,
    )

    assert result.valid is True
    assert result.additional_information == ""
    assert result.symptoms == ["mild headache", "tiredness"]


def test_minimal_payload_excludes_validation_metadata():
    agent = PatientInformationAgent()
    result = agent.process(
        age=35,
        symptoms="Persistent fever",
        duration="4 days",
        additional_information="Low appetite",
    )

    payload = result.to_minimal_payload()
    assert set(payload.keys()) == {
        "age",
        "symptoms",
        "duration",
        "additional_information",
    }
