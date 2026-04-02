from app.db import initialize_database
from app.xml_content_store import export_all_content_to_xml


def main() -> None:
    initialize_database()
    export_all_content_to_xml()
    print("XML export completed")


if __name__ == "__main__":
    main()
