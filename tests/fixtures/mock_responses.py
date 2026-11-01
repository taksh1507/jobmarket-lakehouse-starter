"""Mock HTTP payloads for offline unit testing."""

MOCK_GREENHOUSE_PAYLOAD = {
    "jobs": [
        {
            "id": 123456,
            "title": "Senior Data Engineer",
            "content": "<p>We are seeking a <strong>Senior Data Engineer</strong> experienced in <em>AWS, PySpark, and Apache Iceberg</em>. Compensation: $140,000 - $180,000 USD.</p>",
            "updated_at": "2026-10-15T12:00:00Z",
            "absolute_url": "https://boards.greenhouse.io/company/jobs/123456",
            "location": {"name": "New York, NY (Remote)"},
            "employment_type": "Full-Time",
            "internal_job_id": 999
        }
    ]
}

MOCK_LEVER_PAYLOAD = [
    {
        "id": "lever-uuid-001",
        "text": "Lead Analytics Engineer",
        "descriptionPlain": "Build robust dbt and Snowflake pipelines with Python and SQL. Range: $150,000 - $200,000 USD.",
        "categories": {
            "location": "San Francisco, CA",
            "commitment": "Full-time",
            "team": "Data"
        },
        "workplaceType": "hybrid",
        "hostedUrl": "https://jobs.lever.co/company/lever-uuid-001",
        "applyUrl": "https://jobs.lever.co/company/lever-uuid-001/apply",
        "createdAt": 1729000000000,
        "salaryRange": {"min": 150000, "max": 200000, "currency": "USD"}
    }
]

MOCK_ASHBY_PAYLOAD = {
    "jobs": [
        {
            "id": "ashby-job-1",
            "title": "Data Platform Architect",
            "descriptionPlain": "Architect high-scale Kafka and Spark streaming platforms.",
            "location": "Remote, US",
            "isRemote": True,
            "employmentType": "FullTime",
            "publishedAt": "2026-10-20T10:00:00Z",
            "jobUrl": "https://jobs.ashbyhq.com/company/ashby-job-1",
            "compensation": {"compensationSummary": "$180,000 - $230,000 USD"}
        }
    ]
}

MOCK_SMARTRECRUITERS_PAYLOAD = {
    "content": [
        {
            "id": "sr-job-101",
            "name": "Cloud Data Engineer",
            "company": {"name": "SmartRecruiters Client Corp"},
            "location": {"city": "Austin", "country": "US"},
            "typeOfEmployment": {"label": "Permanent"},
            "releasedDate": "2026-10-18T14:30:00Z",
            "refNumber": "REF-9921"
        }
    ],
    "totalFound": 1
}

MOCK_BREEZY_PAYLOAD = [
    {
        "id": "bz-101",
        "friendly_id": "breezy-job-1",
        "name": "Staff Data Engineer",
        "url": "https://company.breezy.hr/p/breezy-job-1",
        "published_date": "2026-10-25T08:00:00Z",
        "type": {"name": "Full-Time"},
        "location": {"name": "Remote", "is_remote": True},
        "company": {"name": "Breezy Tech"},
        "salary": {"min": 160000, "max": 210000, "currency": "USD"}
    }
]

MOCK_HIMALAYAS_PAYLOAD = {
    "jobs": [
        {
            "guid": "https://himalayas.app/companies/techcorp/jobs/data-engineer",
            "title": "Remote Data Engineer",
            "companyName": "TechCorp",
            "description": "Looking for Python, PostgreSQL, and Docker experts.",
            "location": "Worldwide",
            "employmentType": "Full-Time",
            "minSalary": 120000,
            "maxSalary": 150000,
            "currency": "USD",
            "pubDate": "2026-10-22T09:00:00Z",
            "applicationLink": "https://techcorp.com/apply"
        }
    ]
}

MOCK_REMOTIVE_PAYLOAD = {
    "jobs": [
        {
            "id": 88123,
            "title": "Senior PySpark Developer",
            "company_name": "Remotive Partner",
            "description": "Build lakehouses with Apache Spark and AWS.",
            "candidate_required_location": "USA Only",
            "job_type": "full_time",
            "salary": "$130k - $160k",
            "publication_date": "2026-10-21T11:00:00Z",
            "url": "https://remotive.com/remote-jobs/88123",
            "tags": ["Python", "Spark", "AWS"]
        }
    ]
}

MOCK_ARBEITNOW_PAYLOAD = {
    "data": [
        {
            "slug": "senior-data-architect-berlin",
            "title": "Senior Data Architect",
            "company_name": "Berlin Analytics GmbH",
            "description": "Enterprise Lakehouse architecture with Terraform and AWS.",
            "location": "Berlin, Germany",
            "remote": True,
            "job_types": ["Full Time"],
            "tags": ["AWS", "Terraform", "Python"],
            "created_at": 1729500000,
            "url": "https://www.arbeitnow.com/jobs/senior-data-architect-berlin"
        }
    ]
}

MOCK_PERSONIO_XML = """<?xml version="1.0" encoding="UTF-8"?>
<workzag-jobs>
  <position>
    <id>personio-pos-1</id>
    <name>Senior Backend Engineer (Python)</name>
    <jobDescriptions>
      <jobDescription>
        <value>Build microservices using Python, Docker and AWS.</value>
      </jobDescription>
    </jobDescriptions>
    <office>Munich, Germany</office>
    <employmentType>permanent</employmentType>
    <createdAt>2026-10-19T08:00:00+02:00</createdAt>
  </position>
</workzag-jobs>
"""

MOCK_WORKABLE_PAYLOAD = {
    "jobs": [
        {
            "id": "wk-123",
            "shortcode": "WK123",
            "title": "Lead Data Platform Engineer",
            "description": "<p>Experience with <strong>Kubernetes</strong> and <strong>AWS Glue</strong>.</p>",
            "location": {"location_str": "London, UK"},
            "telecommuting": True,
            "employment_type": "full_time",
            "created_at": "2026-10-12T15:00:00Z",
            "url": "https://apply.workable.com/company/j/WK123",
            "application_url": "https://apply.workable.com/company/j/WK123/apply"
        }
    ]
}

MOCK_RECRUITEE_PAYLOAD = {
    "offers": [
        {
            "id": 7712,
            "title": "Data Pipeline Engineer",
            "description": "Construct ETL workflows in Airflow and AWS.",
            "location": "Amsterdam, Netherlands",
            "country_code": "NL",
            "remote": False,
            "employment_type_code": "full_time",
            "published_at": "2026-10-14T09:00:00Z",
            "careers_url": "https://company.recruitee.com/o/data-pipeline-engineer"
        }
    ]
}

MOCK_WORKDAY_PAYLOAD = {
    "jobPostings": [
        {
            "bulletFields": ["JR-100234"],
            "title": "Principal Big Data Engineer",
            "locationsText": "Dallas, TX",
            "timeType": "Full time",
            "postedOn": "2026-10-17T00:00:00Z",
            "externalPath": "/job/Dallas-TX/Principal-Big-Data-Engineer_JR-100234"
        }
    ]
}

MOCK_TEAMTAILOR_PAYLOAD = {
    "data": [
        {
            "id": "tt-job-55",
            "type": "jobs",
            "attributes": {
                "title": "Senior Data Infrastructure Engineer",
                "body": "Managing Iceberg tables and Kafka streaming pipelines.",
                "remote-status": "remote",
                "employment-type": "full-time",
                "created-at": "2026-10-16T12:00:00Z"
            },
            "links": {
                "careersite-job-url": "https://careers.company.com/jobs/tt-job-55"
            }
        }
    ]
}

MOCK_RIPPLING_PAYLOAD = [
    {
        "id": "rip-99",
        "name": "Data Systems Engineer",
        "description": "Build high-throughput SQL and Spark pipelines.",
        "location": "San Francisco, CA",
        "employmentType": "FULL_TIME",
        "createdAt": "2026-10-11T10:00:00Z",
        "url": "https://ats.rippling.com/company/jobs/rip-99"
    }
]

MOCK_BAMBOOHR_PAYLOAD = {
    "jobOpenings": [
        {
            "id": "bamboo-77",
            "jobOpeningName": "Analytics Infrastructure Engineer",
            "description": "Maintain data lakehouse storage and queries.",
            "location": {"city": "Salt Lake City"},
            "employmentStatus": "Full-Time",
            "dateCreated": "2026-10-10T14:00:00Z",
            "applyUrl": "https://company.bamboohr.com/careers/77"
        }
    ]
}

MOCK_ADZUNA_PAYLOAD = {
    "results": [
        {
            "id": "adz-123456",
            "title": "AWS Cloud Data Engineer",
            "description": "Designing S3 lakehouses and Athena analytical views.",
            "company": {"display_name": "Cloud Solutions LLC"},
            "location": {"display_name": "Seattle, WA"},
            "contract_time": "permanent",
            "salary_min": 135000,
            "salary_max": 175000,
            "created": "2026-10-23T11:00:00Z",
            "redirect_url": "https://www.adzuna.com/land/123456"
        }
    ]
}

MOCK_JOOBLE_PAYLOAD = {
    "jobs": [
        {
            "id": "jooble-8821",
            "title": "Data Engineering Lead",
            "company": "Enterprise Data Corp",
            "snippet": "Lead team building PySpark and Iceberg workflows.",
            "location": "Chicago, IL",
            "type": "Full-time",
            "salary": "$150,000 - $190,000",
            "updated": "2026-10-24T16:00:00Z",
            "link": "https://jooble.org/desc/8821"
        }
    ]
}

MOCK_USAJOBS_PAYLOAD = {
    "SearchResult": {
        "SearchResultItems": [
            {
                "MatchedObjectId": "usajobs-7001",
                "MatchedObjectDescriptor": {
                    "PositionID": "7001",
                    "PositionTitle": "IT Specialist (Data Management)",
                    "OrganizationName": "Department of Energy",
                    "UserArea": {
                        "Details": {
                            "JobSummary": "Support Federal data architecture and cloud platforms."
                        }
                    },
                    "PositionLocation": [{"LocationName": "Washington, DC"}],
                    "PositionSchedule": [{"Name": "Full-Time"}],
                    "PositionRemuneration": [{
                        "MinimumRange": 115000,
                        "MaximumRange": 150000,
                        "Description": "Per Year"
                    }],
                    "PublicationStartDate": "2026-10-19T00:00:00Z",
                    "PositionURI": "https://www.usajobs.gov/job/7001"
                }
            }
        ]
    }
}

