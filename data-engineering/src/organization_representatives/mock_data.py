# Sample users based on the Saayam users table structure

USERS = {
    "SID-001": {
        "user_id": "SID-001",
        "full_name": "John Smith",
        "addr_ln1": "123 Main Street",
        "addr_ln2": None,
        "addr_ln3": None,
        "city_name": "San Ramon",
        "zip_code": "94583",
        "primary_email_address": "john@example.com",
        "primary_phone_number": "+1-925-555-0101",
    },
    "SID-002": {
        "user_id": "SID-002",
        "full_name": "Sarah Johnson",
        "addr_ln1": "456 Park Avenue",
        "addr_ln2": None,
        "addr_ln3": None,
        "city_name": "Dublin",
        "zip_code": "94568",
        "primary_email_address": "sarah@example.com",
        "primary_phone_number": "+1-925-555-0102",
    },
    "SID-003": {
        "user_id": "SID-003",
        "full_name": "Michael Brown",
        "addr_ln1": None,
        "addr_ln2": None,
        "addr_ln3": None,
        "city_name": "Chicago",
        "zip_code": "60601",
        "primary_email_address": "michael@example.com",
        "primary_phone_number": "+1-312-555-0103",
    },
}


# Sample mappings based on the user_org_map table structure

USER_ORG_MAP = [
    {"org_id": "ORG-001", "user_id": "SID-001"},
    {"org_id": "ORG-001", "user_id": "SID-002"},
    {"org_id": "ORG-002", "user_id": "SID-003"},
]


def get_mock_representatives(org_id):
    representatives = []

    for mapping in USER_ORG_MAP:
        if mapping["org_id"] != org_id:
            continue

        user = USERS.get(mapping["user_id"])

        if not user:
            continue

        address_parts = [
            user.get("addr_ln1"),
            user.get("addr_ln2"),
            user.get("addr_ln3"),
            user.get("city_name"),
            user.get("zip_code"),
        ]

        address = ", ".join(
            str(part).strip()
            for part in address_parts
            if part and str(part).strip()
        ) or None

        representatives.append({
            "user_id": user["user_id"],
            "full_name": user["full_name"],
            "address": address,
            "email": user["primary_email_address"],
            "contact_number": user["primary_phone_number"],
        })

    return representatives