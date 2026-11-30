-- Docker bootstrap can publish an offline deterministic snapshot when the
-- optional pinned embedding model is not mounted. Keep synthetic_fixture for
-- test-only snapshots while allowing this explicit runtime provider.
ALTER TABLE kb_embedding_profiles
    DROP CONSTRAINT IF EXISTS kb_embedding_profiles_provider_check;

ALTER TABLE kb_embedding_profiles
    ADD CONSTRAINT kb_embedding_profiles_provider_check
    CHECK (provider IN ('fastembed', 'synthetic_fixture', 'deterministic_bootstrap'));
