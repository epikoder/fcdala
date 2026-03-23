# ============================================================
# PROJECT CONFIGURATION
# Edit this file to rebrand or reconfigure the application.
# All templates and settings import from here.
# ============================================================

PROJECT_CONFIG = {
    # Display name shown in the navbar, page titles, and emails
    "PROJECT_NAME": "FCDALA",

    # Full official name
    "PROJECT_FULL_NAME": "Federal Capital Development Authority Land Allocation",

    # Short tagline shown on the welcome/hero page
    "PROJECT_TAGLINE": "Secure. Transparent. Official Land Allocation for Government Staff.",

    # Contact email shown in footer and system emails
    "SUPPORT_EMAIL": "support@fcdala.gov.ng",

    # DaisyUI theme name — options: corporate, government, light, dark, cupcake, etc.
    "THEME": "corporate",

    # Cooperative options presented in the signup form
    "COOPERATIVE_CHOICES": [
        ("UPIL", "UPIL"),
        ("SPEF", "SPEF"),
        ("PREME", "PREME"),
    ],

    # Membership type options
    "MEMBERSHIP_CHOICES": [
        ("staff", "Staff"),
        ("retired", "Retired"),
        ("deceased", "Deceased"),
        ("others", "Others"),
    ],

    # ID card type options for step 4
    "ID_TYPE_CHOICES": [
        ("nin", "National Identity Number (NIN)"),
        ("voters_card", "Voter's Card"),
        ("drivers_license", "Driver's License"),
        ("intl_passport", "International Passport"),
        ("staff_id", "Staff ID Card"),
    ],

    # Relationship options for next of kin
    "RELATIONSHIP_CHOICES": [
        ("spouse", "Spouse"),
        ("child", "Child"),
        ("parent", "Parent"),
        ("sibling", "Sibling"),
        ("relative", "Relative"),
        ("other", "Other"),
    ],

    # Grade level options
    "GRADE_LEVEL_CHOICES": [(str(i), f"GL-{i:02d}") for i in range(1, 18)],
}
