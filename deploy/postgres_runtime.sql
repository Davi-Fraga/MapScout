-- Execute as the owner of the explicitly prepared, exclusive mapscout_app schema.
-- Runtime identity is provisioned separately; no credential belongs in this file.
GRANT USAGE ON SCHEMA mapscout_app TO mapscout_runtime;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA mapscout_app TO mapscout_runtime;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA mapscout_app TO mapscout_runtime;
REVOKE INSERT, UPDATE ON mapscout_app._mapscout_schema FROM mapscout_runtime;
REVOKE UPDATE ON mapscout_app.opportunity_assessments,
    mapscout_app.opportunity_human_reviews,
    mapscout_app.opportunity_commercial_events,
    mapscout_app.process_evidence_revisions,
    mapscout_app.lead_notes FROM mapscout_runtime;
REVOKE ALL ON SCHEMA mapscout_app FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON ALL TABLES IN SCHEMA mapscout_app FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA mapscout_app FROM PUBLIC, anon, authenticated, service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA mapscout_app
    REVOKE ALL ON TABLES FROM PUBLIC, anon, authenticated, service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA mapscout_app
    REVOKE ALL ON SEQUENCES FROM PUBLIC, anon, authenticated, service_role;
