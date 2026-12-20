import logging
import os
import re

import psycopg2
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, field_validator
from src.organization_representatives.mock_data import get_mock_representatives

logger = logging.getLogger(__name__)

router = APIRouter()

# Database schema
DB_SCHEMA = os.getenv(
    "USER_ORG_SCHEMA",
    "virginia_dev_saayam_rdbms"
)

# Validate schema name before using it in SQL identifiers.
if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", DB_SCHEMA):
    raise ValueError("Invalid database schema configuration")


class OrganizationRepresentativesRequest(BaseModel):
    org_id: str

    @field_validator("org_id")
    @classmethod
    def validate_org_id(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("org_id cannot be empty")

        return value


class Representative(BaseModel):
    user_id: str
    full_name: str | None
    address: str | None
    email: str | None
    contact_number: str | None


class OrganizationRepresentativesResponse(BaseModel):
    org_id: str
    total_representatives: int
    representatives: list[Representative]


def get_db_connection():
    """Create a PostgreSQL database connection."""
    try:
        return psycopg2.connect(
            host=os.getenv("DB_HOST"),
            port=os.getenv("DB_PORT"),
            database=os.getenv("DB_NAME"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
        )
    except Exception:
        logger.exception("Database connection failed")
        return None


@router.post(
    "/organizations/representatives",
    response_model=OrganizationRepresentativesResponse,
)
def get_organization_representatives(
    request: OrganizationRepresentativesRequest,
):
    org_id = request.org_id

    # Use mock data for local testing when enabled.
    use_mock_data = os.getenv("USE_MOCK_DATA", "true").lower() == "true"

    if use_mock_data:
        logger.info("Using mock data for organization %s", org_id)

        representatives = [
            Representative(**representative)
            for representative in get_mock_representatives(org_id)
        ]

        return OrganizationRepresentativesResponse(
            org_id=org_id,
            total_representatives=len(representatives),
            representatives=representatives,
        )

    # Use PostgreSQL when mock data is disabled.
    conn = get_db_connection()

    if not conn:
        raise HTTPException(
            status_code=500,
            detail="Database connection failed",
        )

    cur = None

    try:
        cur = conn.cursor()

        query = f"""
            SELECT DISTINCT
                u.user_id,
                u.full_name,
                NULLIF(
                    CONCAT_WS(', ',
                        NULLIF(TRIM(u.addr_ln1), ''),
                        NULLIF(TRIM(u.addr_ln2), ''),
                        NULLIF(TRIM(u.addr_ln3), ''),
                        NULLIF(TRIM(u.city_name), ''),
                        NULLIF(TRIM(u.zip_code), '')
                    ),
                    ''
                ) AS address,
                u.primary_email_address AS email,
                u.primary_phone_number AS contact_number
            FROM {DB_SCHEMA}.user_org_map uom
            INNER JOIN {DB_SCHEMA}.users u
                ON uom.user_id = u.user_id
            WHERE uom.org_id = %s
            ORDER BY u.full_name;
        """

        cur.execute(query, (org_id,))
        rows = cur.fetchall()

        representatives = [
            Representative(
                user_id=row[0],
                full_name=row[1],
                address=row[2],
                email=row[3],
                contact_number=row[4],
            )
            for row in rows
        ]

        return OrganizationRepresentativesResponse(
            org_id=org_id,
            total_representatives=len(representatives),
            representatives=representatives,
        )

    except Exception:
        logger.exception(
            "Failed to retrieve representatives for organization %s",
            org_id,
        )
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve organization representatives",
        )
    finally:
        if cur:
            try:
             cur.close()
            except Exception:
                logger.exception("Failed to close database cursor")

        try:
            conn.close()
        except Exception:
            logger.exception("Failed to close database connection")