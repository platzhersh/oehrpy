"""Integration tests for composition operations with EHRBase."""

from datetime import datetime, timezone

import pytest

from oehrpy.client import (
    CompositionDeletedError,
    CompositionFormat,
    EHRBaseClient,
    NotFoundError,
    ValidationError,
)
from oehrpy.templates import VitalSignsBuilder


@pytest.mark.integration
class TestCompositionOperations:
    """Test composition CRUD operations against real EHRBase."""

    async def test_create_composition_with_builder(
        self,
        ehrbase_client: EHRBaseClient,
        test_ehr: str,
        vital_signs_template: str,
    ) -> None:
        """Test creating a composition using VitalSignsBuilder."""
        # Build composition using builder
        builder = VitalSignsBuilder(composer_name="Dr. Integration Test")
        builder.add_blood_pressure(systolic=120, diastolic=80)
        builder.add_pulse(rate=72)
        flat_data = builder.build()

        # Submit to EHRBase
        composition = await ehrbase_client.create_composition(
            ehr_id=test_ehr,
            template_id=vital_signs_template,
            composition=flat_data,
            format=CompositionFormat.FLAT,
        )

        assert composition.uid is not None
        assert "::" in composition.uid  # Versioned UID format
        assert composition.ehr_id == test_ehr

    async def test_create_composition_all_vitals(
        self,
        ehrbase_client: EHRBaseClient,
        test_ehr: str,
        vital_signs_template: str,
    ) -> None:
        """Test creating a composition with all vital signs."""
        builder = VitalSignsBuilder(composer_name="Dr. Complete Test")
        builder.add_all_vitals(
            systolic=125,
            diastolic=85,
            pulse=75,
            temperature=37.2,
            respiration=16,
            spo2=98,
        )
        flat_data = builder.build()

        composition = await ehrbase_client.create_composition(
            ehr_id=test_ehr,
            template_id=vital_signs_template,
            composition=flat_data,
            format=CompositionFormat.FLAT,
        )

        assert composition.uid is not None
        assert "::" in composition.uid  # Versioned UID format

    @pytest.mark.ferroehr_xfail(reason="OEH-50: FerroEHR FLAT GET drops nested HISTORY content")
    async def test_get_composition(
        self,
        ehrbase_client: EHRBaseClient,
        test_ehr: str,
        vital_signs_template: str,
    ) -> None:
        """Test retrieving a composition by UID."""
        # Create a composition first
        builder = VitalSignsBuilder(composer_name="Dr. Get Test")
        builder.add_blood_pressure(systolic=130, diastolic=90)
        flat_data = builder.build()

        created = await ehrbase_client.create_composition(
            ehr_id=test_ehr,
            template_id=vital_signs_template,
            composition=flat_data,
            format=CompositionFormat.FLAT,
        )

        # Retrieve it
        retrieved = await ehrbase_client.get_composition(
            ehr_id=test_ehr,
            composition_uid=created.uid,
            format=CompositionFormat.FLAT,
        )

        assert retrieved.uid == created.uid
        assert retrieved.composition is not None

        # Check that blood pressure values are present in FLAT format
        flat_composition = retrieved.composition
        assert any("systolic" in str(key) for key in flat_composition)
        assert any("diastolic" in str(key) for key in flat_composition)

    async def test_get_composition_json_format(
        self,
        ehrbase_client: EHRBaseClient,
        test_ehr: str,
        vital_signs_template: str,
    ) -> None:
        """Test retrieving a composition in JSON (canonical) format."""
        # Create composition
        builder = VitalSignsBuilder(composer_name="Dr. Canonical Test")
        builder.add_pulse(rate=80)
        flat_data = builder.build()

        created = await ehrbase_client.create_composition(
            ehr_id=test_ehr,
            template_id=vital_signs_template,
            composition=flat_data,
            format=CompositionFormat.FLAT,
        )

        # Retrieve in JSON format (EHRBase 2.0 canonical JSON format)
        retrieved = await ehrbase_client.get_composition(
            ehr_id=test_ehr,
            composition_uid=created.uid,
            format=CompositionFormat.JSON,
        )

        assert retrieved.composition is not None
        # JSON/Canonical format should have _type fields
        assert "_type" in retrieved.composition

    async def test_canonical_format_is_accepted(
        self,
        ehrbase_client: EHRBaseClient,
        test_ehr: str,
        vital_signs_template: str,
    ) -> None:
        """The default (CANONICAL) format works for reads and writes."""
        builder = VitalSignsBuilder(composer_name="Dr. Default Format Test")
        builder.add_pulse(rate=72)

        created = await ehrbase_client.create_composition(
            ehr_id=test_ehr,
            template_id=vital_signs_template,
            composition=builder.build(),
            format=CompositionFormat.FLAT,
        )

        retrieved = await ehrbase_client.get_composition(
            ehr_id=test_ehr,
            composition_uid=created.uid,
        )
        assert retrieved.uid == created.uid
        assert retrieved.composition is not None
        assert retrieved.composition["_type"] == "COMPOSITION"

        versioned_object_uid = created.uid.split("::")[0]
        at_time = await ehrbase_client.get_composition_at_time(
            ehr_id=test_ehr,
            versioned_object_uid=versioned_object_uid,
            version_at_time=datetime.now(timezone.utc).isoformat(),
        )
        assert at_time.uid == created.uid

        canonical = {k: v for k, v in retrieved.composition.items() if k != "uid"}
        copy = await ehrbase_client.create_composition(
            ehr_id=test_ehr,
            template_id=vital_signs_template,
            composition=canonical,
            format=CompositionFormat.CANONICAL,
        )
        assert copy.uid and copy.uid != created.uid

        updated = await ehrbase_client.update_composition(
            ehr_id=test_ehr,
            versioned_object_uid=versioned_object_uid,
            preceding_version_uid=created.uid,
            composition=canonical,
            template_id=vital_signs_template,
            format=CompositionFormat.CANONICAL,
        )
        assert updated.uid and updated.uid.endswith("::2")

    async def test_update_composition(
        self,
        ehrbase_client: EHRBaseClient,
        test_ehr: str,
        vital_signs_template: str,
    ) -> None:
        """Test updating an existing composition."""
        # Create initial composition
        builder = VitalSignsBuilder(composer_name="Dr. Update Test")
        builder.add_blood_pressure(systolic=120, diastolic=80)
        flat_data = builder.build()

        created = await ehrbase_client.create_composition(
            ehr_id=test_ehr,
            template_id=vital_signs_template,
            composition=flat_data,
            format=CompositionFormat.FLAT,
        )

        # Update with new values
        updated_builder = VitalSignsBuilder(composer_name="Dr. Update Test")
        updated_builder.add_blood_pressure(systolic=125, diastolic=85)
        updated_builder.add_pulse(rate=75)
        updated_flat_data = updated_builder.build()

        # Extract versioned object UID (uuid part) from full version UID
        versioned_object_uid = created.uid.split("::")[0]

        updated = await ehrbase_client.update_composition(
            ehr_id=test_ehr,
            versioned_object_uid=versioned_object_uid,
            preceding_version_uid=created.uid,
            composition=updated_flat_data,
            template_id=vital_signs_template,
            format=CompositionFormat.FLAT,
        )

        assert updated.uid != created.uid  # New version
        assert updated.uid.startswith(created.uid.split("::")[0])  # Same base UID

    async def test_delete_composition(
        self,
        ehrbase_client: EHRBaseClient,
        test_ehr: str,
        vital_signs_template: str,
    ) -> None:
        """Test deleting a composition."""
        # Create a composition
        builder = VitalSignsBuilder(composer_name="Dr. Delete Test")
        builder.add_temperature(37.0)
        flat_data = builder.build()

        created = await ehrbase_client.create_composition(
            ehr_id=test_ehr,
            template_id=vital_signs_template,
            composition=flat_data,
            format=CompositionFormat.FLAT,
        )

        # Delete it
        await ehrbase_client.delete_composition(
            ehr_id=test_ehr,
            composition_uid=created.uid,
        )

        # Reading the latest version of a deleted composition raises
        with pytest.raises(CompositionDeletedError):
            await ehrbase_client.get_composition(
                ehr_id=test_ehr,
                composition_uid=created.uid.split("::")[0],
                format=CompositionFormat.FLAT,
            )

    async def test_get_nonexistent_composition(
        self,
        ehrbase_client: EHRBaseClient,
        test_ehr: str,
    ) -> None:
        """Test retrieving a non-existent composition raises error."""
        fake_uid = "00000000-0000-0000-0000-000000000000::local.ehrbase.org::1"

        with pytest.raises(NotFoundError):
            await ehrbase_client.get_composition(
                ehr_id=test_ehr,
                composition_uid=fake_uid,
                format=CompositionFormat.FLAT,
            )

    async def test_create_composition_without_template_fails(
        self,
        ehrbase_client: EHRBaseClient,
        test_ehr: str,
    ) -> None:
        """Test that creating composition without template ID fails."""
        flat_data = {
            "ctx/language": "en",
            "ctx/territory": "US",
        }

        # Should fail because template_id is required for FLAT format
        with pytest.raises((ValidationError, Exception)):
            await ehrbase_client.create_composition(
                ehr_id=test_ehr,
                composition=flat_data,
                template_id=None,
                format=CompositionFormat.FLAT,
            )

    @pytest.mark.skip(
        reason="VitalSignsBuilder uses fixed paths without indices - "
        "multiple add_blood_pressure() calls overwrite the same keys"
    )
    async def test_multiple_events_same_observation(
        self,
        ehrbase_client: EHRBaseClient,
        test_ehr: str,
        vital_signs_template: str,
    ) -> None:
        """Test adding multiple blood pressure readings in one composition.

        NOTE: This test is skipped because VitalSignsBuilder doesn't support
        multiple observations of the same type. Each call to add_blood_pressure()
        overwrites the previous values since it uses the same FLAT path prefix.

        To add multiple blood pressure readings, use FlatBuilder directly with
        indexed paths like:
            flat.set_quantity("bp:0/systolic", 120, "mm[Hg]")
            flat.set_quantity("bp:1/systolic", 125, "mm[Hg]")
        """
        builder = VitalSignsBuilder(composer_name="Dr. Multi Event Test")

        # Add multiple BP readings
        builder.add_blood_pressure(systolic=120, diastolic=80)
        builder.add_blood_pressure(systolic=125, diastolic=82)
        builder.add_blood_pressure(systolic=118, diastolic=78)

        flat_data = builder.build()

        composition = await ehrbase_client.create_composition(
            ehr_id=test_ehr,
            template_id=vital_signs_template,
            composition=flat_data,
            format=CompositionFormat.FLAT,
        )

        assert composition.uid is not None

        # Retrieve and verify multiple events
        retrieved = await ehrbase_client.get_composition(
            ehr_id=test_ehr,
            composition_uid=composition.uid,
            format=CompositionFormat.FLAT,
        )

        flat_composition = retrieved.composition

        # Check that we have blood pressure data - EHRBase 2.0 may use different path formats
        # Look for systolic values (there should be 3 with magnitudes 120, 125, 118)
        systolic_keys = [k for k in flat_composition if "systolic" in k and "magnitude" in k]
        systolic_values = [flat_composition[k] for k in systolic_keys]

        # Verify we got all three blood pressure readings
        assert len(systolic_keys) >= 3, (
            f"Expected 3 systolic readings, got {len(systolic_keys)}: {systolic_keys}"
        )
        assert 120.0 in systolic_values or 120 in systolic_values
        assert 125.0 in systolic_values or 125 in systolic_values
        assert 118.0 in systolic_values or 118 in systolic_values
