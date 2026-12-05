ALTER TABLE opportunities
    DROP CONSTRAINT opportunities_assistance_level_check,
    ADD CONSTRAINT opportunities_assistance_level_check CHECK (assistance_level BETWEEN 0 AND 4);
