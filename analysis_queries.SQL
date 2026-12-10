


-- QUESTION 1: TOTAL DISTINCT REQUEST VOLUME

SELECT COUNT(DISTINCT unique_key) AS total_requests
FROM service_requests;


-- QUESTION 2: TOP 10 COMPLAINT CATEGORIES BY COUNT

SELECT complaint_type, COUNT(*) AS request_count
FROM service_requests
WHERE complaint_type IS NOT NULL
GROUP BY complaint_type
ORDER BY request_count DESC
LIMIT 10;


-- QUESTION 3: AGENCY WORKLOAD DISTRIBUTION

SELECT agency, COUNT(*) AS request_count,
       ROUND(COUNT(*) * 100.0 /
       (SELECT COUNT(*) FROM service_requests), 2) AS percentage
FROM service_requests
GROUP BY agency
ORDER BY request_count DESC;


-- QUESTION 4: REQUEST VOLUME BY BOROUGH

SELECT borough, COUNT(*) AS request_count
FROM service_requests
GROUP BY borough
ORDER BY request_count DESC;


-- QUESTION 5: MONTHLY REQUEST TREND

-- Sample dataset counts
SELECT DATE_FORMAT(created_date, '%Y-%m') AS month,
       COUNT(*) AS request_count
FROM service_requests
WHERE created_date IS NOT NULL
GROUP BY month
ORDER BY month;

-- Full API monthly counts
SELECT month, request_count
FROM monthly_request_counts
ORDER BY month;


-- QUESTION 6: DEMAND BY WEEKDAY AND HOUR

SELECT WEEKDAY(created_date) AS day_number,
       DAYNAME(created_date) AS weekday,
       HOUR(created_date) AS hour,
       COUNT(*) AS request_count
FROM service_requests
WHERE created_date IS NOT NULL
GROUP BY day_number, weekday, hour
ORDER BY day_number, hour;


-- QUESTION 7: REQUEST STATUS DISTRIBUTION

SELECT status, COUNT(*) AS request_count
FROM service_requests
GROUP BY status
ORDER BY request_count DESC;


-- QUESTION 8: DESCRIPTIVE STATISTICS

-- Mean, minimum, maximum, range, variance and standard deviation

SELECT COUNT(*) AS valid_count,
       AVG(resolution_hours) AS mean_hours,
       MIN(resolution_hours) AS minimum_hours,
       MAX(resolution_hours) AS maximum_hours,
       MAX(resolution_hours) - MIN(resolution_hours) AS range_hours,
       VAR_SAMP(resolution_hours) AS variance,
       STDDEV_SAMP(resolution_hours) AS standard_deviation
FROM service_requests
WHERE resolution_hours >= 0;

-- Mode

SELECT resolution_hours AS mode_hours,
       COUNT(*) AS frequency
FROM service_requests
WHERE resolution_hours >= 0
GROUP BY resolution_hours
ORDER BY frequency DESC, mode_hours
LIMIT 1;

-- Prepare valid resolution durations

DROP TEMPORARY TABLE IF EXISTS valid_resolution;

CREATE TEMPORARY TABLE valid_resolution AS
SELECT unique_key, complaint_type, agency, resolution_hours,
       ROW_NUMBER() OVER (ORDER BY resolution_hours, unique_key) AS rn,
       COUNT(*) OVER () AS n
FROM service_requests
WHERE resolution_hours >= 0;

-- Median

SELECT AVG(resolution_hours) AS median_hours
FROM valid_resolution
WHERE rn IN (FLOOR((n+1)/2), FLOOR((n+2)/2));

-- Quartiles

SELECT COUNT(*) INTO @n FROM valid_resolution;

SET @p1 = 1 + (@n - 1) * 0.25;
SET @p3 = 1 + (@n - 1) * 0.75;

SELECT SUM(resolution_hours * (1 - ABS(rn - @p1)))
INTO @q1
FROM valid_resolution
WHERE rn IN (FLOOR(@p1), CEIL(@p1));

SELECT SUM(resolution_hours * (1 - ABS(rn - @p3)))
INTO @q3
FROM valid_resolution
WHERE rn IN (FLOOR(@p3), CEIL(@p3));

SELECT @q1 AS Q1, @q3 AS Q3,
       @q3 - @q1 AS IQR;


-- QUESTION 9: MEDIAN RESOLUTION BY COMPLAINT CATEGORY

DROP TEMPORARY TABLE IF EXISTS category_medians;

CREATE TEMPORARY TABLE category_medians AS
WITH ranked AS (
    SELECT complaint_type, resolution_hours,
           ROW_NUMBER() OVER (
               PARTITION BY complaint_type
               ORDER BY resolution_hours, unique_key
           ) AS rn,
           COUNT(*) OVER (PARTITION BY complaint_type) AS n
    FROM valid_resolution
    WHERE complaint_type IS NOT NULL
)
SELECT complaint_type,
       MAX(n) AS valid_duration_count,
       AVG(resolution_hours) AS median_hours
FROM ranked
WHERE rn IN (FLOOR((n+1)/2), FLOOR((n+2)/2))
GROUP BY complaint_type;

SELECT *
FROM category_medians
ORDER BY median_hours DESC;


-- QUESTION 10: MEDIAN RESOLUTION BY AGENCY

WITH ranked AS (
    SELECT agency, resolution_hours,
           ROW_NUMBER() OVER (
               PARTITION BY agency
               ORDER BY resolution_hours, unique_key
           ) AS rn,
           COUNT(*) OVER (PARTITION BY agency) AS n
    FROM valid_resolution
),
medians AS (
    SELECT agency,
           MAX(n) AS valid_duration_count,
           AVG(resolution_hours) AS median_hours
    FROM ranked
    WHERE rn IN (FLOOR((n+1)/2), FLOOR((n+2)/2))
    GROUP BY agency
)
SELECT s.agency,
       COUNT(*) AS request_count,
       COALESCE(m.valid_duration_count, 0) AS valid_duration_count,
       m.median_hours
FROM service_requests s
LEFT JOIN medians m ON s.agency <=> m.agency
GROUP BY s.agency, m.valid_duration_count, m.median_hours
ORDER BY median_hours DESC;


-- QUESTION 11: IQR-BASED OUTLIER INVESTIGATION

SET @iqr = @q3 - @q1;
SET @lower = @q1 - 1.5 * @iqr;
SET @upper = @q3 + 1.5 * @iqr;

-- Outlier boundaries

SELECT @lower AS lower_bound,
       @upper AS upper_bound;

-- Total outliers

SELECT COUNT(*) AS outlier_count
FROM valid_resolution
WHERE resolution_hours < @lower
   OR resolution_hours > @upper;

-- Top 10 longest flagged cases

SELECT unique_key, complaint_type, agency, resolution_hours
FROM valid_resolution
WHERE resolution_hours < @lower
   OR resolution_hours > @upper
ORDER BY resolution_hours DESC
LIMIT 10;


-- QUESTION 12: RESOLUTION-TIME SKEWNESS AND DISTRIBUTION

SELECT AVG(resolution_hours), STDDEV_SAMP(resolution_hours)
INTO @mean, @std
FROM valid_resolution;

SELECT CASE
       WHEN @n > 2 AND @std > 0
       THEN @n / ((@n-1) * (@n-2)) *
       SUM(POWER((resolution_hours-@mean)/@std, 3))
       END AS skewness
FROM valid_resolution;

-- Resolution time distribution

SELECT CASE
           WHEN resolution_hours <= 24 THEN '0-24 hours'
           WHEN resolution_hours <= 48 THEN '24-48 hours'
           WHEN resolution_hours <= 72 THEN '48-72 hours'
           ELSE 'Above 72 hours'
       END AS duration_group,
       COUNT(*) AS request_count
FROM valid_resolution
GROUP BY duration_group;


-- QUESTION 13: GEOGRAPHIC COMPLAINT CONCENTRATION

SELECT borough,
       COUNT(*) AS request_count,
       ROUND(COUNT(*) * 100.0 /
       (SELECT COUNT(*) FROM service_requests), 2) AS percentage
FROM service_requests
GROUP BY borough
ORDER BY request_count DESC;


-- QUESTION 14: RECORDED CLOSURE-RATE COMPARISON

SELECT borough,
       COUNT(*) AS total_requests,
       COUNT(closed_date) AS recorded_closed,
       COUNT(*) - COUNT(closed_date) AS no_closure_date,
       ROUND(COUNT(closed_date) * 100.0 / COUNT(*), 2) AS closure_rate
FROM service_requests
GROUP BY borough
ORDER BY closure_rate DESC;


-- QUESTION 15: HIGH VOLUME AND LONG MEDIAN RESOLUTION

DROP TEMPORARY TABLE IF EXISTS priority;

CREATE TEMPORARY TABLE priority AS
SELECT s.complaint_type,
       COUNT(DISTINCT s.unique_key) AS request_count,
       m.valid_duration_count,
       m.median_hours
FROM service_requests s
JOIN category_medians m
ON s.complaint_type = m.complaint_type
WHERE m.valid_duration_count >= 30
GROUP BY s.complaint_type,
         m.valid_duration_count,
         m.median_hours;

-- Calculate 75th percentile thresholds

WITH ranked AS (
    SELECT request_count, median_hours,
           ROW_NUMBER() OVER (ORDER BY request_count) AS vr,
           ROW_NUMBER() OVER (ORDER BY median_hours) AS dr,
           1 + (COUNT(*) OVER () - 1) * 0.75 AS p
    FROM priority
)
SELECT
    SUM(CASE WHEN vr IN (FLOOR(p), CEIL(p))
        THEN request_count * (1 - ABS(vr-p)) END),
    SUM(CASE WHEN dr IN (FLOOR(p), CEIL(p))
        THEN median_hours * (1 - ABS(dr-p)) END)
INTO @volume_limit, @duration_limit
FROM ranked;

-- Display thresholds

SELECT @volume_limit AS volume_threshold,
       @duration_limit AS duration_threshold;

-- Identify high-priority complaint categories

SELECT *
FROM priority
WHERE request_count >= @volume_limit
  AND median_hours >= @duration_limit
ORDER BY request_count DESC;
