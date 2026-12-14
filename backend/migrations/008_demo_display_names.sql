UPDATE accounts AS account
SET display_name = demo.name
FROM (VALUES
    ('giaovien', 'Cô Lan', ' · giáo viên demo'),
    ('minhanh', 'Minh Anh', ' · hồ sơ demo'),
    ('giahuy', 'Gia Huy', ' · hồ sơ demo')
) AS demo(username, name, suffix)
WHERE account.username = demo.username
  AND account.display_name = demo.name || demo.suffix;

UPDATE profiles AS profile
SET display_name = demo.name
FROM (VALUES
    ('DEMO-STUDENT-01', 'Minh Anh'),
    ('DEMO-STUDENT-02', 'Gia Huy')
) AS demo(student_id, name)
WHERE profile.student_id = demo.student_id
  AND profile.display_name = demo.name || ' · hồ sơ demo';
