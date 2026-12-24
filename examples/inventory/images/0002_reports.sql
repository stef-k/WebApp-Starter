-- Each equipment report shares its record's optimistic revision check.
ALTER TABLE equipment ADD COLUMN description TEXT NOT NULL DEFAULT '';
