-- 14_frequently_paired_skills.sql
-- Co-occurrence matrix: Identifies pairs of technical skills frequently demanded together.
SELECT
    s1.skill_name AS skill_a,
    s2.skill_name AS skill_b,
    COUNT(DISTINCT s1.canonical_job_id) AS co_occurrence_count
FROM jobmarket_lakehouse.silver_job_skills s1
JOIN jobmarket_lakehouse.silver_job_skills s2
    ON s1.canonical_job_id = s2.canonical_job_id
    AND s1.skill_name < s2.skill_name
GROUP BY s1.skill_name, s2.skill_name
HAVING COUNT(DISTINCT s1.canonical_job_id) >= 5
ORDER BY co_occurrence_count DESC
LIMIT 30;

