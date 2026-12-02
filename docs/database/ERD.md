# ERD (generated from SQLAlchemy metadata)
```mermaid
erDiagram
  access_logs {
    CHAR accessor_user_id
    CHAR patient_id
    VARCHAR resource
    VARCHAR purpose
    CHAR authorized_by_consent_id
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  active_ingredients {
    VARCHAR name
    VARCHAR name_ar
    VARCHAR rxnorm_id
    VARCHAR class_name
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  allergies {
    VARCHAR allergen_name
    VARCHAR kind
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  audit_logs {
    CHAR actor_user_id
    VARCHAR actor_label
    VARCHAR action
    VARCHAR resource_type
    VARCHAR resource_id
    VARCHAR ip
    JSON detail
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  communication_templates {
    VARCHAR key
    VARCHAR text_ar
    VARCHAR text_en
    VARCHAR category
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  inactive_ingredients {
    VARCHAR name
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  interaction_sources {
    VARCHAR name
    VARCHAR kind
    VARCHAR url
    VARCHAR license
    VARCHAR version
    DATE last_updated
    BOOLEAN is_synthetic_test_data
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  medical_conditions {
    VARCHAR name
    VARCHAR code_system
    VARCHAR code
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  pharmacies {
    VARCHAR name
    VARCHAR license_number
    TEXT emergency_guidance
    BOOLEAN is_active
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  system_settings {
    VARCHAR key PK
    JSON value
    DATETIME updated_at
  }
  users {
    VARCHAR email
    VARCHAR phone
    VARCHAR password_hash
    VARCHAR full_name
    VARCHAR preferred_language
    BOOLEAN is_active
    BOOLEAN email_verified
    VARCHAR email_verification_token_hash
    INTEGER failed_logins
    DATETIME locked_until
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  consent_records {
    CHAR user_id
    VARCHAR kind
    BOOLEAN granted
    JSON scope
    VARCHAR text_version
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  drug_interactions {
    VARCHAR category
    TEXT description
    VARCHAR severity
    TEXT consequences
    TEXT recommended_action
    CHAR source_id
    VARCHAR source_reference
    DATE last_updated
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  medications {
    VARCHAR name
    VARCHAR name_ar
    VARCHAR strength
    VARCHAR dosage_form
    VARCHAR manufacturer
    VARCHAR barcode
    VARCHAR registration_number
    BOOLEAN inactive_ingredients_known
    CHAR source_id
    DATE last_verified
    BOOLEAN is_active
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  notifications {
    CHAR user_id
    VARCHAR kind
    VARCHAR title
    TEXT body
    DATETIME read_at
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  password_reset_tokens {
    CHAR user_id
    VARCHAR token_hash
    DATETIME expires_at
    DATETIME used_at
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  patient_profiles {
    CHAR user_id
    DATE date_of_birth
    TEXT notes
    DATETIME health_data_consent_at
    BOOLEAN is_demo_data
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  pharmacy_branches {
    CHAR pharmacy_id
    VARCHAR name
    VARCHAR address
    VARCHAR city
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  user_roles {
    CHAR user_id
    VARCHAR role
    CHAR pharmacy_id
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  user_sessions {
    CHAR user_id
    VARCHAR refresh_token_hash
    DATETIME expires_at
    DATETIME revoked_at
    VARCHAR user_agent
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  adverse_reactions {
    CHAR patient_id
    VARCHAR medication_name
    VARCHAR active_ingredient
    DATE taken_on
    TEXT what_happened
    VARCHAR onset_after
    BOOLEAN stopped_medication
    BOOLEAN sought_medical_attention
    BOOLEAN hospitalized
    BOOLEAN recurred
    BOOLEAN confirmed_by_professional
    VARCHAR severity_reported
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  counter_devices {
    CHAR pharmacy_id
    CHAR branch_id
    VARCHAR label
    VARCHAR token_hash
    BOOLEAN is_active
    DATETIME last_seen_at
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  emergency_contacts {
    CHAR patient_id
    VARCHAR name
    VARCHAR phone
    VARCHAR relationship
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  interaction_check_logs {
    CHAR patient_id
    VARCHAR check_type
    JSON medication_ids
    VARCHAR overall_level
    JSON result
    VARCHAR data_source_status
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  interaction_ingredients {
    CHAR interaction_id
    CHAR active_ingredient_id
    VARCHAR other_term
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  medical_reports {
    CHAR patient_id
    VARCHAR language
    JSON sections
    CHAR medication_id
    BLOB pdf_bytes
    VARCHAR share_token_hash
    DATETIME share_expires_at
    VARCHAR share_recipient
    CHAR shared_consent_id
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  medication_brands {
    CHAR medication_id
    VARCHAR brand_name
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  medication_ingredients {
    CHAR medication_id
    CHAR active_ingredient_id
    CHAR inactive_ingredient_id
    VARCHAR amount
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  medication_scans {
    CHAR patient_id
    TEXT ocr_text
    FLOAT ocr_confidence
    JSON detected
    JSON candidates
    VARCHAR outcome
    CHAR confirmed_medication_id
    DATETIME confirmed_at
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  patient_allergies {
    CHAR patient_id
    CHAR allergy_id
    VARCHAR medication_name
    VARCHAR active_ingredient
    VARCHAR inactive_ingredient
    VARCHAR reaction_type
    TEXT symptoms
    VARCHAR severity_reported
    DATE reaction_date
    TEXT notes
    VARCHAR information_source
    VARCHAR verification_status
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  patient_conditions {
    CHAR patient_id
    CHAR condition_id
    VARCHAR verification_status
    TEXT notes
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  patient_medications {
    CHAR patient_id
    CHAR medication_id
    VARCHAR custom_name
    VARCHAR status
    DATE start_date
    DATE end_date
    TEXT patient_entered_instructions
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  pharmacy_staff {
    CHAR pharmacy_id
    CHAR branch_id
    CHAR user_id
    VARCHAR role
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  communication_sessions {
    CHAR device_id
    CHAR pharmacy_id
    VARCHAR language
    VARCHAR status
    DATETIME started_at
    DATETIME ended_at
    BOOLEAN consent_to_store
    DATETIME consent_at
    BOOLEAN staff_assistance_requested
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  medication_reminders {
    CHAR patient_id
    CHAR patient_medication_id
    JSON times_of_day
    VARCHAR frequency
    JSON days_of_week
    DATE start_date
    DATE end_date
    VARCHAR schedule_source
    TEXT patient_entered_instructions
    BOOLEAN is_active
    INTEGER grace_minutes
    VARCHAR timezone
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  reaction_symptoms {
    CHAR reaction_id
    VARCHAR symptom
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  communication_messages {
    CHAR session_id
    VARCHAR sender
    TEXT text
    VARCHAR source
    BOOLEAN confirmed_by_sender
    BOOLEAN redacted
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  patient_requests {
    CHAR session_id
    JSON button_keys
    TEXT free_text
    BOOLEAN redacted
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  reminder_events {
    CHAR reminder_id
    DATETIME scheduled_for
    VARCHAR status
    DATETIME confirmed_at
    CHAR id PK
    DATETIME created_at
    DATETIME updated_at
  }
  users ||--o{ consent_records : user_id
  interaction_sources ||--o{ drug_interactions : source_id
  interaction_sources ||--o{ medications : source_id
  users ||--o{ notifications : user_id
  users ||--o{ password_reset_tokens : user_id
  users ||--o{ patient_profiles : user_id
  pharmacies ||--o{ pharmacy_branches : pharmacy_id
  users ||--o{ user_roles : user_id
  pharmacies ||--o{ user_roles : pharmacy_id
  users ||--o{ user_sessions : user_id
  patient_profiles ||--o{ adverse_reactions : patient_id
  pharmacies ||--o{ counter_devices : pharmacy_id
  pharmacy_branches ||--o{ counter_devices : branch_id
  patient_profiles ||--o{ emergency_contacts : patient_id
  patient_profiles ||--o{ interaction_check_logs : patient_id
  active_ingredients ||--o{ interaction_ingredients : active_ingredient_id
  drug_interactions ||--o{ interaction_ingredients : interaction_id
  medications ||--o{ medical_reports : medication_id
  consent_records ||--o{ medical_reports : shared_consent_id
  patient_profiles ||--o{ medical_reports : patient_id
  medications ||--o{ medication_brands : medication_id
  medications ||--o{ medication_ingredients : medication_id
  active_ingredients ||--o{ medication_ingredients : active_ingredient_id
  inactive_ingredients ||--o{ medication_ingredients : inactive_ingredient_id
  medications ||--o{ medication_scans : confirmed_medication_id
  patient_profiles ||--o{ medication_scans : patient_id
  patient_profiles ||--o{ patient_allergies : patient_id
  allergies ||--o{ patient_allergies : allergy_id
  patient_profiles ||--o{ patient_conditions : patient_id
  medical_conditions ||--o{ patient_conditions : condition_id
  medications ||--o{ patient_medications : medication_id
  patient_profiles ||--o{ patient_medications : patient_id
  pharmacy_branches ||--o{ pharmacy_staff : branch_id
  pharmacies ||--o{ pharmacy_staff : pharmacy_id
  users ||--o{ pharmacy_staff : user_id
  counter_devices ||--o{ communication_sessions : device_id
  pharmacies ||--o{ communication_sessions : pharmacy_id
  patient_profiles ||--o{ medication_reminders : patient_id
  patient_medications ||--o{ medication_reminders : patient_medication_id
  adverse_reactions ||--o{ reaction_symptoms : reaction_id
  communication_sessions ||--o{ communication_messages : session_id
  communication_sessions ||--o{ patient_requests : session_id
  medication_reminders ||--o{ reminder_events : reminder_id
```