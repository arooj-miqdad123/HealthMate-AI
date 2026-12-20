# Testing Guide & Test Cases: HealthMate AI

## 1. Testing Methodology

HealthMate AI uses **pytest** for automated unit and integration testing. All external Google Gemini API calls are mocked using `unittest.mock.MagicMock` and `types.SimpleNamespace`, so the complete suite runs fast, deterministically, and **without requiring a real Gemini API key**.

Run the suite with:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

## 2. Test Coverage by Module

### `tests/test_patient_agent.py` — Patient Information Agent
| Test Case | Purpose | Expected Outcome |
|---|---|---|
| `test_valid_patient_information` | Exact sample input (`22`, `"Fever and headache"`, `"2 days"`, `"Feeling tired"`) | `valid=True`, exact structured dictionary |
| `test_missing_age` | Age is `None` | `valid=False`, `"age"` in `missing_fields` |
| `test_invalid_age_out_of_range_and_non_numeric` | Negative, `150`, string, and boolean ages | `valid=False` with clear error |
| `test_empty_symptoms` | Blank string and punctuation-only string | `valid=False`, `"symptoms"` in `missing_fields` |
| `test_missing_duration` | Empty duration string | `valid=False`, `"duration"` in `missing_fields` |
| `test_optional_additional_information_is_not_invented` | `additional_information=None` and duplicate symptoms | `valid=True`, empty string, deduplicated list |
| `test_minimal_payload_excludes_validation_metadata` | Data minimization helper | Only `age`, `symptoms`, `duration`, `additional_information` |

### `tests/test_urgency_agent.py` — Urgency Assessment Agent
| Test Case | Purpose | Expected Outcome |
|---|---|---|
| `test_emergency_severe_breathing_difficulty` | Scenario C check | `EMERGENCY`, `is_emergency=True` |
| `test_emergency_chest_pain` | Chest pain sign | `EMERGENCY` |
| `test_emergency_stroke_warning_signs` | Facial drooping & slurred speech | `EMERGENCY` |
| `test_emergency_other_warning_signs` | Unconsciousness, uncontrolled bleeding, throat swelling | `EMERGENCY` for all three |
| `test_needs_medical_consultation_persistent_fever` | Scenario B check | `NEEDS MEDICAL CONSULTATION` |
| `test_needs_medical_consultation_prolonged_duration` | Mild cough lasting 6 days | `NEEDS MEDICAL CONSULTATION` |
| `test_general_guidance_case` | Scenario A check | `GENERAL GUIDANCE`, no warning signs |
| `test_multiple_symptoms_emergency_overrides_lower_urgency` | Mixed mild, fever, and chest pain | `EMERGENCY` overrides lower rules |
| `test_negated_emergency_phrase_does_not_false_trigger` | `"No chest pain"` in notes | Remains `GENERAL GUIDANCE` |
| `test_invalid_patient_record_raises_value_error` | Guard invalid input | Raises `ValueError` |

### `tests/test_guidance_agent.py` — Healthcare Guidance Agent
| Test Case | Purpose | Expected Outcome |
|---|---|---|
| `test_successful_gemini_response` | Valid mocked JSON response from Gemini | `source="gemini"`, structured fields populated |
| `test_missing_api_key_uses_safe_fallback` | Missing `GEMINI_API_KEY` | `source="fallback"`, safe recommendations returned |
| `test_api_failure_uses_safe_fallback_without_leaking_error` | Mocked exception containing secret string | `source="fallback"`, secret never leaked |
| `test_malformed_json_response_uses_safe_fallback` | Non-JSON model response | `source="fallback"` |
| `test_dosage_lines_are_filtered_from_gemini_output` | Model returns `"500 mg"` dosage | Dosage line removed automatically |
| `test_emergency_does_not_call_gemini_or_contradict_urgency` | Direct emergency call | Gemini NOT called; `source="emergency_protocol"` |

### `tests/test_orchestrator.py` — Central Orchestrator
| Test Case | Purpose | Expected Outcome |
|---|---|---|
| `test_orchestrator_complete_non_emergency_workflow_with_gemini` | Full 3-agent happy path | `status="completed"`, 3 trace steps, Gemini called once |
| `test_orchestrator_invalid_input_stops_before_urgency_and_guidance` | Missing required inputs | `status="invalid_input"`, agents 2 & 3 skipped |
| `test_orchestrator_emergency_short_circuits_and_bypasses_gemini` | Emergency input | `status="emergency"`, Gemini never called |
| `test_orchestrator_medical_consultation_with_gemini_failure_fallback` | API failure during consultation case | `status="completed"`, `source="fallback"` |
| `test_orchestrator_works_without_api_key` | End-to-end offline operation | `status="completed"`, `source="fallback"` |
