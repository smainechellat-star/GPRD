"""
GPRD - Database initialization.
"""
import sqlite3
from pathlib import Path

from sqlalchemy import inspect, text, insert, select
from sqlalchemy.exc import SQLAlchemyError

from database.base import Base
from database import models  # noqa: F401
from database import models_report  # noqa: F401  (Report Generator tables)
from database import reference_models  # noqa: F401 (Unified citation engine tables)
from database.session import engine
from config.paths import paths, ensure_directories
from core.exceptions import DatabaseInitializationError
from loguru import logger


REQUIRED_TABLES = [
    "projects", "samples", "petrographic_image_sets", "petrographic_images",
    "bibliographic_references", "reference_pages", "knowledge_chunks",
    "petrographic_analyses", "analysis_images", "reference_images",
    "identified_components", "texture_observations", "rock_classifications",
    "classification_schemes", "classification_criteria",
    "depositional_environments", "depositional_interpretations",
    "interpretation_evidence", "interpretation_alternatives",
    "lithology_types", "sedimentary_structures",
    "measured_sections", "section_beds", "section_observations",
    "section_samples", "lithology_intervals", "facies_associations",
    "stratigraphic_trends", "stratigraphic_interpretations", "section_images",
    # Report Generator tables
    "reports", "report_sections", "report_assets",
    "report_citations", "report_templates",
    "extracted_bibliography_entries", "extracted_intext_citations", "citation_entry_links",
]

REQUIRED_COLUMNS = {
    "bibliographic_references": [
        ("publisher", "VARCHAR(250)"),
        ("edition", "VARCHAR(50)"),
        ("journal_name", "VARCHAR(250)"),
        ("volume", "VARCHAR(50)"),
        ("issue", "VARCHAR(50)"),
        ("page_range", "VARCHAR(50)"),
        ("isbn", "VARCHAR(50)"),
        ("issn", "VARCHAR(50)"),
        ("doi", "VARCHAR(250)"),
        ("url", "VARCHAR(500)"),
        ("access_date", "VARCHAR(50)"),
        ("metadata_verified", "BOOLEAN DEFAULT 0"),
    ],
    "petrographic_images": [
        ("microns_per_pixel", "REAL"),
        ("calibration_reference_px", "REAL"),
    ],
    "knowledge_chunks": [("chunk_type", "VARCHAR(20) DEFAULT 'body'")],
    "identified_components": [("source", "VARCHAR(20) DEFAULT 'manual'")],
    "rock_classifications": [
        ("rock_family",         "VARCHAR(60)"),
        ("wentworth_class",     "VARCHAR(60)"),
        ("dott_name",           "VARCHAR(120)"),
        ("embry_klovan_name",   "VARCHAR(120)"),
        ("folk_carbonate_name", "VARCHAR(120)"),
        ("schmid_name",         "VARCHAR(120)"),
        ("evaporite_name",      "VARCHAR(120)"),
        ("final_name",          "VARCHAR(120)"),
        ("final_scheme",        "VARCHAR(50)"),
        ("validated_at",        "DATETIME"),
        ("validated_by",        "VARCHAR(150)"),
    ],
    "section_beds": [
        ("contact_type", "VARCHAR(20) DEFAULT 'solid'"),
        ("systems_tract", "VARCHAR(20)"),
        ("sea_level_value", "REAL"),
        ("display_order", "INTEGER DEFAULT 0"),
        ("geological_age", "VARCHAR(100)"),
    ],
    "section_samples": [
        ("geological_age", "VARCHAR(100)"),
        ("bed_id", "INTEGER"),
    ],
    "measured_sections": [
        ("log_offsets", "TEXT"),
    ],
}

# ---- Classification scheme seeds ----
CLASSIFICATION_SCHEME_SEED = [
    ("wentworth_1922", "Wentworth grain-size scale", "Wentworth, C.K. (1922). A scale of grade and class terms for clastic sediments. Journal of Geology, 30(5), 377-392.", "1922", 1),
    ("folk_1974", "Folk sandstone classification", "Folk, R.L. (1974). Petrology of Sedimentary Rocks. Hemphill Publishing, Austin.", "1974", 2),
    ("dott_1964", "Dott sandstone classification", "Dott, R.H. (1964). Wacke, graywacke and matrix—what approach to immature sandstone classification? Journal of Sedimentary Research, 34(3), 625-632.", "1964", 3),
    ("dunham_1962", "Dunham carbonate classification", "Dunham, R.J. (1962). Classification of carbonate rocks according to depositional texture. AAPG Memoir 1, 108-121.", "1962", 4),
    ("embry_klovan_1971", "Embry & Klovan carbonate extension", "Embry, A.F. & Klovan, J.E. (1971). A late Devonian reef tract on northeastern Banks Island, NWT. Bulletin of Canadian Petroleum Geology, 19(4), 730-781.", "1971", 5),
    ("folk_carbonate_1962", "Folk carbonate classification", "Folk, R.L. (1959). Practical petrographic classification of limestones. AAPG Bulletin, 43(1), 1-38. Folk, R.L. (1962). Spectral subdivision of limestone types. AAPG Memoir 1, 62-84.", "1959/1962", 6),
    ("schmid_1981", "Schmid volcaniclastic classification", "Schmid, R. (1981). Descriptive nomenclature and classification of pyroclastic deposits and fragments: recommendations of the IUGS Subcommission. Geology, 9(2), 41-43.", "1981", 7),
    ("evaporite_mineralogic", "Evaporite mineralogical-textural classification", "Standard petrographic reference (Warren, 2016; Flügel, 2010).", "1.0", 8),
]

CLASSIFICATION_CRITERIA_SEED = [
    ("dott_1964",         "matrix_arenite_max",     15.0, "%", "Matrix threshold between arenite and wacke"),
    ("dott_1964",         "quartz_arenite_min",     95.0, "%", "Q/(Q+F+L) threshold for quartz arenite"),
    ("embry_klovan_1971", "coarse_allochem_min",    10.0, "%", "Minimum allochems >2 mm for floatstone/rudstone"),
    ("embry_klovan_1971", "matrix_floatstone_min",  10.0, "%", "Matrix threshold between floatstone and rudstone"),
]

DEPOSITIONAL_ENVIRONMENT_SEED = [
    ("cont_alluvial_fan", "Alluvial fan", "Continental", "Siliciclastic", "High", "Coarse clastic wedge at mountain front"),
    ("cont_fluvial_ch", "Fluvial channel", "Continental", "Siliciclastic", "Moderate", "Active fluvial channel deposits"),
    ("cont_floodplain", "Fluvial floodplain", "Continental", "Siliciclastic", "Low", "Overbank fines deposited during floods"),
    ("cont_lacustrine", "Lacustrine", "Continental", "Mixed", "Low", "Lake deposits, often laminated"),
    ("cont_aeolian", "Aeolian", "Continental", "Siliciclastic", "High", "Wind-reworked sand"),
    ("trans_delta", "Delta", "Transitional", "Mixed", "Moderate", "River-mouth depositional system"),
    ("trans_estuary", "Estuary", "Transitional", "Mixed", "Moderate", "Drowned river valley with tidal influence"),
    ("trans_lagoon", "Lagoon", "Transitional", "Carbonate", "Low", "Protected shallow water body, often restricted"),
    ("trans_tidal_flat", "Tidal flat", "Transitional", "Carbonate", "Low", "Intertidal mud/carbonate flat"),
    ("trans_sabkha", "Sabkha", "Transitional", "Evaporitic", "Low", "Supratidal evaporitic flat"),
    ("trans_beach", "Beach / shoreface", "Transitional", "Siliciclastic", "High", "Wave-reworked shoreline sand"),
    ("mar_shallow_shelf", "Shallow marine shelf", "Marine", "Mixed", "Moderate", "Open shallow-marine environment below fair-weather wave base"),
    ("mar_upper_shoreface", "Upper shoreface", "Marine", "Siliciclastic", "High", "Wave-agitated shallow marine sand"),
    ("mar_carb_shoal", "Carbonate shoal", "Marine", "Carbonate", "High", "Washed carbonate sand, mud-free"),
    ("mar_platform_margin", "Carbonate platform margin", "Marine", "Carbonate", "High", "Seaward margin of carbonate platform"),
    ("mar_reef_core", "Reef core", "Marine", "Carbonate", "High", "Framework-building organisms in growth position"),
    ("mar_back_reef", "Back-reef / lagoon", "Marine", "Carbonate", "Low", "Protected area landward of reef"),
    ("mar_fore_reef", "Fore-reef", "Marine", "Carbonate", "Moderate", "Seaward reef slope with resedimented material"),
    ("mar_open_platform", "Open carbonate platform", "Marine", "Carbonate", "Moderate", "Subtidal platform with mixed mud and grains"),
    ("mar_slope", "Slope", "Marine", "Mixed", "Moderate", "Steepened transition to basin floor"),
    ("mar_basin", "Deep marine basin", "Marine", "Mixed", "Low", "Low-energy deposition below storm wave base"),
    ("mar_submarine_fan", "Submarine fan", "Marine", "Siliciclastic", "High", "Gravity-flow deposits at basin margin"),
    ("mar_pelagic", "Pelagic", "Marine", "Mixed", "Low", "Open-ocean settling of fine particles"),
    ("oth_uncertain", "Uncertain / undetermined", "Other", None, None, "Insufficient evidence to assign an environment"),
]

LITHOLOGY_TYPE_SEED = [
    ("limestone", "Limestone", "Carbonate", "▤", "#BDD7EE", 10),
    ("dolostone", "Dolostone", "Carbonate", "▥", "#9DC3E6", 11),
    ("marl", "Marl", "Carbonate", "▦", "#F4D5C2", 12),
    ("chert", "Chert", "Siliceous", "▩", "#B4A7D6", 13),
    ("sandstone", "Sandstone", "Siliciclastic", "⠿", "#FFE699", 20),
    ("siltstone", "Siltstone", "Siliciclastic", "⠷", "#F2DDB4", 21),
    ("shale", "Shale", "Siliciclastic", "≡", "#A6A6A6", 22),
    ("mudstone", "Mudstone", "Siliciclastic", "─", "#B3B3B3", 23),
    ("conglomerate", "Conglomerate", "Siliciclastic", "○", "#F4B183", 24),
    ("breccia", "Breccia", "Siliciclastic", "◈", "#F8CBAD", 25),
    ("evaporite", "Evaporite (undifferentiated)", "Evaporitic", "✕", "#FFE699", 30),
    ("gypsum", "Gypsum", "Evaporitic", "✕", "#FFE699", 31),
    ("anhydrite", "Anhydrite", "Evaporitic", "✚", "#FFD966", 32),
    ("halite", "Halite", "Evaporitic", "□", "#DDEBF7", 33),
    ("coal", "Coal", "Organic", "▬", "#404040", 40),
    ("volcaniclastic", "Volcaniclastic (undifferentiated)", "Volcaniclastic", "✱", "#C6A0CB", 50),
    ("tuff", "Tuff", "Volcaniclastic", "✱", "#C6A0CB", 51),
    ("other", "Other / undifferentiated", "Other", "?", "#D9D9D9", 99),
]

SEDIMENTARY_STRUCTURE_SEED = [
    ("cross_bedding_tabular", "Tabular cross-bedding", "Bedding", "Straight planar foresets"),
    ("cross_bedding_trough", "Trough cross-bedding", "Bedding", "Curved scoured foresets"),
    ("parallel_lamination", "Parallel lamination", "Lamination", "Millimetre-scale planar lamination"),
    ("horizontal_lamination", "Horizontal lamination", "Lamination", "Horizontal to sub-horizontal lamination"),
    ("hcs", "Hummocky cross-stratification", "Bedding", "Storm-generated hummocky bedding"),
    ("swaley", "Swaley cross-stratification", "Bedding", "Storm-generated swaley bedding"),
    ("ripples_asym", "Asymmetric ripples", "Ripples", "Current-formed ripples"),
    ("ripples_sym", "Symmetric ripples", "Ripples", "Wave-formed ripples"),
    ("flaser_bedding", "Flaser bedding", "Bedding", "Sand lenses within mud"),
    ("wavy_bedding", "Wavy bedding", "Bedding", "Alternating sand and mud lenses"),
    ("lenticular_bedding", "Lenticular bedding", "Bedding", "Disconnected sand lenses in mud"),
    ("graded_bedding", "Graded bedding", "Grading", "Systematic vertical grain-size change"),
    ("normal_grading", "Normal grading", "Grading", "Fining upward within bed"),
    ("inverse_grading", "Inverse grading", "Grading", "Coarsening upward within bed"),
    ("bioturbation_light", "Light bioturbation", "Bioturbation", "Low-intensity burrowing"),
    ("bioturbation_moderate", "Moderate bioturbation", "Bioturbation", "Moderate burrowing"),
    ("bioturbation_intense", "Intense bioturbation", "Bioturbation", "Complete mottling"),
    ("burrows", "Distinct burrows", "Bioturbation", "Identifiable burrow structures"),
    ("rootlets", "Rootlets", "Pedogenic", "Plant root traces"),
    ("mudcracks", "Mudcracks", "Pedogenic", "Desiccation cracks"),
    ("hardground", "Hardground", "Diagenetic", "Early-cemented seafloor surface"),
    ("erosional_surface", "Erosional surface", "Contact", "Scoured or erosive contact"),
    ("scoured_base", "Scoured base", "Contact", "Sharp, eroded base to a bed"),
    ("concretions", "Concretions", "Diagenetic", "Nodular to spherical cemented masses"),
    ("stylolites", "Stylolites", "Diagenetic", "Pressure-dissolution seams"),
    ("nodular_bedding", "Nodular bedding", "Bedding", "Nodular to nodular-marly fabric"),
    ("enterolithic", "Enterolithic folding", "Diagenetic", "Intra-evaporite deformation"),
]

# ---- Report template seeds ----
REPORT_TEMPLATE_SEED = [
    ("individual_sample_v1", "Individual Sample Report", "individual_sample",
     "Detailed petrographic report for a single sample.", "en", "A4", "portrait"),
    ("comparative_samples_v1", "Comparative Sample Report", "comparative_samples",
     "Comparison of multiple samples.", "en", "A4", "portrait"),
    ("stratigraphic_section_v1", "Stratigraphic Section Report", "stratigraphic_section",
     "Report based on a measured section.", "en", "A4", "portrait"),
    ("integrated_geological_v1", "Integrated Geological Report", "integrated_geological",
     "Combines petrography and stratigraphy.", "en", "A4", "portrait"),
]


def _column_exists(connection, table: str, column: str) -> bool:
    result = connection.execute(text(f"PRAGMA table_info({table})"))
    return any(row[1] == column for row in result)


def _apply_column_migrations() -> list[str]:
    added: list[str] = []
    with engine.begin() as connection:
        for table, columns in REQUIRED_COLUMNS.items():
            for column, sql_type in columns:
                if not _column_exists(connection, table, column):
                    connection.execute(
                        text(f"ALTER TABLE {table} ADD COLUMN {column} {sql_type}")
                    )
                    added.append(f"{table}.{column}")
                    logger.info(f"Migration: added column {table}.{column} {sql_type}")
    if not added:
        logger.info("Migrations (columns): nothing to add, schema up to date.")
    return added


def _seed_classification_lookup() -> None:
    from database.models import ClassificationScheme, ClassificationCriterion
    added_schemes = added_criteria = 0
    with engine.begin() as connection:
        for engine_key, name, citation, version, priority in CLASSIFICATION_SCHEME_SEED:
            if connection.execute(
                select(ClassificationScheme.id).where(
                    ClassificationScheme.engine_key == engine_key
                )
            ).scalar():
                continue
            connection.execute(
                insert(ClassificationScheme).values(
                    engine_key=engine_key, name=name, citation=citation,
                    version=version, priority=priority, is_active=True,
                )
            )
            added_schemes += 1
        for engine_key, key, value, unit, description in CLASSIFICATION_CRITERIA_SEED:
            scheme_id = connection.execute(
                select(ClassificationScheme.id).where(
                    ClassificationScheme.engine_key == engine_key
                )
            ).scalar()
            if scheme_id is None:
                continue
            if connection.execute(
                select(ClassificationCriterion.id).where(
                    ClassificationCriterion.scheme_id == scheme_id,
                    ClassificationCriterion.criterion_key == key,
                )
            ).scalar():
                continue
            connection.execute(
                insert(ClassificationCriterion).values(
                    scheme_id=scheme_id, criterion_key=key,
                    criterion_value=value, unit=unit, description=description,
                )
            )
            added_criteria += 1
    if added_schemes or added_criteria:
        logger.info(
            f"Seeded classification lookup: {added_schemes} scheme(s), "
            f"{added_criteria} criterion row(s)."
        )


def _seed_depositional_environments() -> None:
    from database.models import DepositionalEnvironment
    added = 0
    with engine.begin() as connection:
        for code, name, category, subcategory, energy, description in DEPOSITIONAL_ENVIRONMENT_SEED:
            if connection.execute(
                select(DepositionalEnvironment.id).where(
                    DepositionalEnvironment.code == code
                )
            ).scalar():
                continue
            connection.execute(
                insert(DepositionalEnvironment).values(
                    code=code, name=name, category=category,
                    subcategory=subcategory, energy_level=energy,
                    description=description, is_active=True,
                )
            )
            added += 1
    if added:
        logger.info(f"Seeded depositional environments: {added} row(s).")


def _seed_lithology_types() -> None:
    from database.models import LithologyType
    added = 0
    with engine.begin() as connection:
        for code, name, category, symbol, color_hex, display_order in LITHOLOGY_TYPE_SEED:
            if connection.execute(
                select(LithologyType.id).where(LithologyType.code == code)
            ).scalar():
                continue
            connection.execute(
                insert(LithologyType).values(
                    code=code, name=name, category=category, symbol=symbol,
                    color_hex=color_hex, display_order=display_order, is_active=True,
                )
            )
            added += 1
    if added:
        logger.info(f"Seeded lithology types: {added} row(s).")


def _seed_sedimentary_structures() -> None:
    from database.models import SedimentaryStructure
    added = 0
    with engine.begin() as connection:
        for code, name, category, description in SEDIMENTARY_STRUCTURE_SEED:
            if connection.execute(
                select(SedimentaryStructure.id).where(
                    SedimentaryStructure.code == code
                )
            ).scalar():
                continue
            connection.execute(
                insert(SedimentaryStructure).values(
                    code=code, name=name, category=category,
                    description=description, is_active=True,
                )
            )
            added += 1
    if added:
        logger.info(f"Seeded sedimentary structures: {added} row(s).")


def _seed_report_templates() -> None:
    from database.models_report import ReportTemplate
    added = 0
    with engine.begin() as connection:
        for key, name, rtype, description, language, page, orient in REPORT_TEMPLATE_SEED:
            if connection.execute(
                select(ReportTemplate.id).where(ReportTemplate.template_key == key)
            ).scalar():
                continue
            connection.execute(
                insert(ReportTemplate).values(
                    template_key=key, name=name, report_type=rtype,
                    description=description, default_language=language,
                    default_page_size=page, default_orientation=orient,
                    is_active=True,
                )
            )
            added += 1
    if added:
        logger.info(f"Seeded report templates: {added} row(s).")


def _migrate_language_check_to_range() -> bool:
    db_path = str(paths.database_file)
    if not Path(db_path).exists():
        return False
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()
        row = cur.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='bibliographic_references'"
        ).fetchone()
        if not row or not row[0]:
            return False
        old_sql: str = row[0]
        if "ck_reference_language_range" in old_sql:
            return False
        if (
            "ck_reference_language" not in old_sql
            and "IN ('en', 'fr', 'de', 'es', 'ar', 'other')" not in old_sql
        ):
            return False

        new_sql = old_sql.replace("VARCHAR(8)", "VARCHAR(16)")
        new_sql = new_sql.replace(
            "CONSTRAINT ck_reference_language CHECK (language IN ('en', 'fr', 'de', 'es', 'ar', 'other'))",
            "CONSTRAINT ck_reference_language_range CHECK (length(language) >= 2 AND length(language) <= 16)",
        )
        if new_sql == old_sql:
            return False

        new_sql_table = new_sql.replace(
            "CREATE TABLE bibliographic_references",
            "CREATE TABLE bibliographic_references_new",
            1,
        )
        index_rows = cur.execute(
            "SELECT name, sql FROM sqlite_master WHERE type='index' "
            "AND tbl_name='bibliographic_references' AND sql IS NOT NULL"
        ).fetchall()
        count_before = cur.execute(
            "SELECT COUNT(*) FROM bibliographic_references"
        ).fetchone()[0]

        cur.execute("PRAGMA foreign_keys=OFF")
        try:
            cur.execute("BEGIN")
            cur.execute(new_sql_table)
            cur.execute(
                "INSERT INTO bibliographic_references_new "
                "SELECT * FROM bibliographic_references"
            )
            if (
                cur.execute(
                    "SELECT COUNT(*) FROM bibliographic_references_new"
                ).fetchone()[0] != count_before
            ):
                raise RuntimeError("Row count mismatch")
            cur.execute("DROP TABLE bibliographic_references")
            cur.execute(
                "ALTER TABLE bibliographic_references_new "
                "RENAME TO bibliographic_references"
            )
            for _idx_name, idx_sql in index_rows:
                cur.execute(idx_sql)
            if cur.execute("PRAGMA foreign_key_check").fetchall():
                raise RuntimeError("FK integrity failed")
            cur.execute("COMMIT")
        except Exception:
            try:
                cur.execute("ROLLBACK")
            except Exception:
                pass
            raise
        finally:
            cur.execute("PRAGMA foreign_keys=ON")
        return True
    finally:
        conn.close()


def initialize_database() -> Path:
    try:
        ensure_directories(paths)
        logger.info("Initializing GPRD database...")
        Base.metadata.create_all(bind=engine)
        _apply_column_migrations()
        _seed_classification_lookup()
        _seed_depositional_environments()
        _seed_lithology_types()
        _seed_sedimentary_structures()
        _seed_report_templates()
        _migrate_language_check_to_range()
        try:
            from services.search_index import create_fts_index, rebuild_if_stale
            create_fts_index()
            rebuild_if_stale()
        except Exception as exc:
            logger.warning(f"FTS5 setup skipped: {exc}")
        logger.success(f"Database initialized successfully: {paths.database_file}")
        return paths.database_file
    except (SQLAlchemyError, OSError) as exc:
        raise DatabaseInitializationError(
            f"Unable to initialize GPRD database: {exc}"
        ) from exc


def verify_database() -> dict:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        inspector = inspect(engine)
        table_names = inspector.get_table_names()
        present_tables = [t for t in REQUIRED_TABLES if t in table_names]
        missing_tables = [t for t in REQUIRED_TABLES if t not in table_names]
        column_status: dict[str, dict[str, bool]] = {}
        missing_columns: list[str] = []

        for table, cols in REQUIRED_COLUMNS.items():
            col_names = [c for (c, _t) in cols]
            if table not in table_names:
                column_status[table] = {c: False for c in col_names}
                missing_columns.extend(f"{table}.{c}" for c in col_names)
                continue
            existing = {col["name"] for col in inspector.get_columns(table)}
            status = {c: (c in existing) for c in col_names}
            column_status[table] = status
            for c, present in status.items():
                if not present:
                    missing_columns.append(f"{table}.{c}")

        fts_present = "knowledge_chunks_fts" in inspector.get_table_names()
        result = {
            "connected": True,
            "database_file": str(paths.database_file),
            "exists": paths.database_file.exists(),
            "tables": table_names,
            "required_tables": list(REQUIRED_TABLES),
            "present_required": present_tables,
            "missing_tables": missing_tables,
            "all_required_present": len(missing_tables) == 0,
            "column_status": column_status,
            "missing_columns": missing_columns,
            "all_columns_present": len(missing_columns) == 0,
            "fts5_enabled": fts_present,
        }
        logger.info(f"Database verification: {result}")
        return result
    except SQLAlchemyError as exc:
        raise DatabaseInitializationError(
            f"Unable to verify GPRD database: {exc}"
        ) from exc


if __name__ == "__main__":
    database_file = initialize_database()
    result = verify_database()
    print(f"Database file: {database_file}")
    print(f"All required tables present: {result['all_required_present']}")
    print(f"All required columns present: {result['all_columns_present']}")
    print("GPRD database is ready.")