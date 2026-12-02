import uuid
from datetime import date, datetime
from sqlalchemy import String, Boolean, Date, ForeignKey, Text, Float, JSON, UniqueConstraint, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.session import Base
from .base import UTCDateTime
from .base import IdMixin, TimestampMixin


# ---------------- patients ----------------
class PatientProfile(IdMixin, TimestampMixin, Base):
    __tablename__ = "patient_profiles"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    date_of_birth: Mapped[date] = mapped_column(Date)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    health_data_consent_at: Mapped[datetime] = mapped_column(UTCDateTime)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, default=False)
    conditions: Mapped[list["PatientCondition"]] = relationship(cascade="all, delete-orphan")
    emergency_contact: Mapped["EmergencyContact | None"] = relationship(cascade="all, delete-orphan", uselist=False)


class MedicalCondition(IdMixin, TimestampMixin, Base):
    __tablename__ = "medical_conditions"
    name: Mapped[str] = mapped_column(String(200), unique=True)
    code_system: Mapped[str | None] = mapped_column(String(50), nullable=True)
    code: Mapped[str | None] = mapped_column(String(50), nullable=True)


class PatientCondition(IdMixin, TimestampMixin, Base):
    __tablename__ = "patient_conditions"
    patient_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True)
    condition_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("medical_conditions.id"))
    verification_status: Mapped[str] = mapped_column(String(30), default="patient_reported")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    condition: Mapped[MedicalCondition] = relationship()
    __table_args__ = (UniqueConstraint("patient_id", "condition_id"),)


class EmergencyContact(IdMixin, TimestampMixin, Base):
    __tablename__ = "emergency_contacts"
    patient_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    phone: Mapped[str] = mapped_column(String(32))
    relationship_: Mapped[str | None] = mapped_column("relationship", String(60), nullable=True)


# ---------------- drug data ----------------
class DataSource(IdMixin, TimestampMixin, Base):
    """Provenance record for any clinical data (drug catalog, ingredients, interactions)."""
    __tablename__ = "interaction_sources"
    name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(30), default="interaction")  # interaction | catalog
    url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    license: Mapped[str | None] = mapped_column(String(200), nullable=True)
    version: Mapped[str | None] = mapped_column(String(100), nullable=True)
    last_updated: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_synthetic_test_data: Mapped[bool] = mapped_column(Boolean, default=False)
    __table_args__ = (UniqueConstraint("name", "kind", "version"),)


class ActiveIngredient(IdMixin, TimestampMixin, Base):
    __tablename__ = "active_ingredients"
    name: Mapped[str] = mapped_column(String(200), unique=True, index=True)  # normalized lower-case
    name_ar: Mapped[str | None] = mapped_column(String(200), nullable=True)
    rxnorm_id: Mapped[str | None] = mapped_column(String(30), nullable=True)
    class_name: Mapped[str | None] = mapped_column(String(200), nullable=True)  # only from a cited source


class InactiveIngredient(IdMixin, TimestampMixin, Base):
    __tablename__ = "inactive_ingredients"
    name: Mapped[str] = mapped_column(String(200), unique=True, index=True)


class Medication(IdMixin, TimestampMixin, Base):
    __tablename__ = "medications"
    name: Mapped[str] = mapped_column(String(300), index=True)
    name_ar: Mapped[str | None] = mapped_column(String(300), nullable=True)
    strength: Mapped[str | None] = mapped_column(String(100), nullable=True)  # normalized e.g. "500 mg"
    dosage_form: Mapped[str | None] = mapped_column(String(100), nullable=True)
    manufacturer: Mapped[str | None] = mapped_column(String(200), nullable=True)
    barcode: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    registration_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    inactive_ingredients_known: Mapped[bool] = mapped_column(Boolean, default=False)
    source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("interaction_sources.id"), nullable=True)
    last_verified: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    ingredients: Mapped[list["MedicationIngredient"]] = relationship(cascade="all, delete-orphan", lazy="selectin")
    source: Mapped[DataSource | None] = relationship(lazy="selectin")
    brands: Mapped[list["MedicationBrand"]] = relationship(cascade="all, delete-orphan", lazy="selectin")
    __table_args__ = (UniqueConstraint("name", "strength", "dosage_form", "manufacturer", name="uq_med_identity"),)


class MedicationBrand(IdMixin, TimestampMixin, Base):
    __tablename__ = "medication_brands"
    medication_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("medications.id", ondelete="CASCADE"), index=True)
    brand_name: Mapped[str] = mapped_column(String(300), index=True)


class MedicationIngredient(IdMixin, TimestampMixin, Base):
    __tablename__ = "medication_ingredients"
    medication_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("medications.id", ondelete="CASCADE"), index=True)
    active_ingredient_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("active_ingredients.id"), nullable=True)
    inactive_ingredient_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("inactive_ingredients.id"), nullable=True)
    amount: Mapped[str | None] = mapped_column(String(100), nullable=True)
    active: Mapped[ActiveIngredient | None] = relationship(lazy="selectin")
    inactive: Mapped[InactiveIngredient | None] = relationship(lazy="selectin")
    __table_args__ = (CheckConstraint("(active_ingredient_id IS NULL) <> (inactive_ingredient_id IS NULL)",
                                      name="ck_exactly_one_ingredient"),)


class PatientMedication(IdMixin, TimestampMixin, Base):
    __tablename__ = "patient_medications"
    patient_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True)
    medication_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("medications.id"), nullable=True)
    custom_name: Mapped[str | None] = mapped_column(String(300), nullable=True)  # unmatched manual entry
    status: Mapped[str] = mapped_column(String(20), default="current")  # current | previous
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    patient_entered_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    medication: Mapped[Medication | None] = relationship(lazy="selectin")
    __table_args__ = (CheckConstraint("medication_id IS NOT NULL OR custom_name IS NOT NULL", name="ck_med_or_name"),)


class MedicationScan(IdMixin, TimestampMixin, Base):
    __tablename__ = "medication_scans"
    patient_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True)
    ocr_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    ocr_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    detected: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    candidates: Mapped[list | None] = mapped_column(JSON, nullable=True)
    outcome: Mapped[str] = mapped_column(String(30))  # candidates | low_confidence | ocr_unavailable
    confirmed_medication_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("medications.id"), nullable=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


# ---------------- allergies ----------------
class Allergy(IdMixin, TimestampMixin, Base):
    """Catalog entry of an allergen (ingredient or medication name)."""
    __tablename__ = "allergies"
    allergen_name: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    kind: Mapped[str] = mapped_column(String(20), default="ingredient")


VERIFICATION = ("confirmed_by_professional", "patient_reported", "suspected", "ruled_out")
SEVERITY = ("mild", "moderate", "severe", "life_threatening", "unknown")


class PatientAllergy(IdMixin, TimestampMixin, Base):
    __tablename__ = "patient_allergies"
    patient_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True)
    allergy_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("allergies.id"), nullable=True)
    medication_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    active_ingredient: Mapped[str | None] = mapped_column(String(200), nullable=True)
    inactive_ingredient: Mapped[str | None] = mapped_column(String(200), nullable=True)
    reaction_type: Mapped[str | None] = mapped_column(String(200), nullable=True)
    symptoms: Mapped[str | None] = mapped_column(Text, nullable=True)
    severity_reported: Mapped[str] = mapped_column(String(20), default="unknown")
    reaction_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    information_source: Mapped[str | None] = mapped_column(String(200), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(30), default="patient_reported")
    __table_args__ = (CheckConstraint(
        "medication_name IS NOT NULL OR active_ingredient IS NOT NULL OR inactive_ingredient IS NOT NULL",
        name="ck_allergen_present"),)


class AdverseReaction(IdMixin, TimestampMixin, Base):
    __tablename__ = "adverse_reactions"
    patient_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True)
    medication_name: Mapped[str] = mapped_column(String(300))
    active_ingredient: Mapped[str | None] = mapped_column(String(200), nullable=True)
    taken_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    what_happened: Mapped[str] = mapped_column(Text)
    onset_after: Mapped[str | None] = mapped_column(String(100), nullable=True)
    stopped_medication: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    sought_medical_attention: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    hospitalized: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    recurred: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    confirmed_by_professional: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    severity_reported: Mapped[str] = mapped_column(String(20), default="unknown")
    symptoms: Mapped[list["ReactionSymptom"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class ReactionSymptom(IdMixin, TimestampMixin, Base):
    __tablename__ = "reaction_symptoms"
    reaction_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("adverse_reactions.id", ondelete="CASCADE"), index=True)
    symptom: Mapped[str] = mapped_column(String(200))


# ---------------- interactions ----------------
class DrugInteraction(IdMixin, TimestampMixin, Base):
    __tablename__ = "drug_interactions"
    category: Mapped[str] = mapped_column(String(30), default="drug_drug")  # drug_drug|drug_food|drug_supplement|contraindication
    description: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(50))  # verbatim from source
    consequences: Mapped[str | None] = mapped_column(Text, nullable=True)
    recommended_action: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("interaction_sources.id"))
    source_reference: Mapped[str | None] = mapped_column(String(500), nullable=True)
    last_updated: Mapped[date | None] = mapped_column(Date, nullable=True)
    ingredients: Mapped[list["InteractionIngredient"]] = relationship(cascade="all, delete-orphan", lazy="selectin")
    source: Mapped[DataSource] = relationship(lazy="selectin")


class InteractionIngredient(IdMixin, TimestampMixin, Base):
    __tablename__ = "interaction_ingredients"
    interaction_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("drug_interactions.id", ondelete="CASCADE"), index=True)
    active_ingredient_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("active_ingredients.id"), nullable=True)
    other_term: Mapped[str | None] = mapped_column(String(200), nullable=True)  # food / supplement term
    ingredient: Mapped[ActiveIngredient | None] = relationship(lazy="selectin")


class InteractionCheckLog(IdMixin, TimestampMixin, Base):
    __tablename__ = "interaction_check_logs"
    patient_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True)
    check_type: Mapped[str] = mapped_column(String(20))  # allergy | interaction | combined
    medication_ids: Mapped[list] = mapped_column(JSON)
    overall_level: Mapped[str] = mapped_column(String(30))
    result: Mapped[dict] = mapped_column(JSON)
    data_source_status: Mapped[str] = mapped_column(String(30))


# ---------------- condition -> ingredient caution rules (third database) ----------------
class ConditionIngredientRule(IdMixin, TimestampMixin, Base):
    """A cited statement that a medicine ingredient may not be suitable for people with a condition.

    Every row must carry a source name + URL and the date it was read. Rows are 'sourced_not_clinically_reviewed'
    until a clinician reviews them. Nothing here is invented: the statement text paraphrases the cited page.
    """
    __tablename__ = "condition_ingredient_rules"
    condition_key: Mapped[str] = mapped_column(String(40), index=True)
    condition_en: Mapped[str] = mapped_column(String(120))
    condition_ar: Mapped[str] = mapped_column(String(120))
    ingredient: Mapped[str] = mapped_column(String(200), index=True)  # normalized lower-case active ingredient
    statement_en: Mapped[str] = mapped_column(Text)
    source_name: Mapped[str] = mapped_column(String(200))
    source_url: Mapped[str] = mapped_column(String(500))
    retrieved_on: Mapped[date] = mapped_column(Date)
    verification_status: Mapped[str] = mapped_column(String(40), default="sourced_not_clinically_reviewed")
    __table_args__ = (UniqueConstraint("condition_key", "ingredient", "source_url", name="uq_cond_ing_src"),)
