"""Unit tests for deterministic idempotency key generation."""

from aegis_pipeline.idempotency import generate_operation_key


def test_operation_key_reproducibility():
    """Verify identical inputs produce the identical operation key."""
    key1 = generate_operation_key(
        source_fingerprint="sha256_fp_1111",
        stage_name="STRUCTURE",
        stage_version="1.0.0",
        config_hash="cfg_hash_2222",
        provider="openai",
        model="gpt-5.6",
        schema_version="1.0.0",
    )
    key2 = generate_operation_key(
        source_fingerprint="sha256_fp_1111",
        stage_name="STRUCTURE",
        stage_version="1.0.0",
        config_hash="cfg_hash_2222",
        provider="openai",
        model="gpt-5.6",
        schema_version="1.0.0",
    )
    assert key1 == key2
    assert len(key1) == 64


def test_operation_key_sensitivity():
    """Verify changing any parameter alters the operation key."""
    base_params = {
        "source_fingerprint": "sha256_fp_1111",
        "stage_name": "STRUCTURE",
        "stage_version": "1.0.0",
        "config_hash": "cfg_hash_2222",
        "provider": "openai",
        "model": "gpt-5.6",
        "schema_version": "1.0.0",
    }
    base_key = generate_operation_key(**base_params)

    # Change stage version
    params_diff_stage = dict(base_params, stage_version="1.1.0")
    assert generate_operation_key(**params_diff_stage) != base_key

    # Change model
    params_diff_model = dict(base_params, model="gpt-4o")
    assert generate_operation_key(**params_diff_model) != base_key

    # Change config
    params_diff_cfg = dict(base_params, config_hash="cfg_hash_9999")
    assert generate_operation_key(**params_diff_cfg) != base_key
