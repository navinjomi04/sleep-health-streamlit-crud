"""Streamlit CRUD dashboard for MCA411-2 Regular Lab Exercise 10."""

import pandas as pd
import streamlit as st

import db_operations


st.set_page_config(page_title="Sleep Health DB Manager", layout="wide")

STUDENT_NAME = "Navin Jomi K"
REGISTER_NUMBER = "2647239"
CLASS_NAME = "2 MCA B"
RECORD_COLUMNS = list(db_operations.COLUMNS)
PAGES = ("Dashboard", "Create", "Read", "Update", "Delete")


def show_notice() -> None:
    notice = st.session_state.pop("notice", None)
    if notice is not None:
        level, message = notice
        if level == "success":
            st.success(message)
        else:
            st.error(message)


def dataframe_from_records(records: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(records, columns=RECORD_COLUMNS)


def show_dashboard(records: list[dict]) -> None:
    st.title("Sleep Health & Lifestyle Analytics")
    st.caption("Database overview and sleep-health indicators")
    frame = dataframe_from_records(records)

    total = len(frame)
    average_sleep = frame["sleep_duration"].mean() if total else 0
    average_quality = frame["quality_of_sleep"].mean() if total else 0
    average_stress = frame["stress_level"].mean() if total else 0

    metric_columns = st.columns(4)
    metric_columns[0].metric("Total records", f"{total:,}", border=True)
    metric_columns[1].metric(
        "Avg sleep duration", f"{average_sleep:.2f} h" if total else "—", border=True
    )
    metric_columns[2].metric(
        "Avg quality of sleep",
        f"{average_quality:.2f} / 10" if total else "—",
        border=True,
    )
    metric_columns[3].metric(
        "Avg stress level",
        f"{average_stress:.2f} / 10" if total else "—",
        border=True,
    )

    if frame.empty:
        st.info("No sleep records are available yet. Seed the database from the CSV.")
        return

    occupation_chart = (
        frame.groupby("occupation", as_index=False)["sleep_duration"]
        .mean()
        .rename(
            columns={
                "occupation": "Occupation",
                "sleep_duration": "Average sleep duration (hours)",
            }
        )
        .sort_values("Average sleep duration (hours)", ascending=False)
    )
    disorder_chart = (
        frame["sleep_disorder"]
        .fillna("None")
        .value_counts()
        .rename_axis("Sleep disorder")
        .reset_index(name="Records")
    )

    chart_columns = st.columns(2)
    with chart_columns[0]:
        with st.container(border=True):
            st.subheader("Average sleep by occupation")
            st.bar_chart(
                occupation_chart,
                x="Occupation",
                y="Average sleep duration (hours)",
                alt="Average sleep duration by occupation",
            )
    with chart_columns[1]:
        with st.container(border=True):
            st.subheader("Sleep disorder distribution")
            st.bar_chart(
                disorder_chart,
                x="Sleep disorder",
                y="Records",
                alt="Number of records by sleep disorder",
            )


def show_create_page(db_type: str) -> None:
    st.title("Create a sleep record")
    st.caption("Add a new record to the selected database.")

    with st.form("create_record_form", clear_on_submit=False):
        first, second, third = st.columns(3)
        with first:
            person_id = st.number_input(
                "Person ID", min_value=1, max_value=2147483647, step=1
            )
            gender = st.selectbox("Gender", ("Female", "Male", "Other"))
            age = st.number_input("Age", min_value=1, max_value=120, step=1)
        with second:
            occupation = st.text_input("Occupation")
            sleep_duration = st.number_input(
                "Sleep duration (hours)",
                min_value=0.0,
                max_value=24.0,
                value=7.0,
                step=0.1,
                format="%.1f",
            )
            quality = st.number_input(
                "Quality of sleep (1–10)",
                min_value=1.0,
                max_value=10.0,
                value=7.0,
                step=0.1,
                format="%.1f",
            )
        with third:
            stress = st.number_input(
                "Stress level (1–10)", min_value=1, max_value=10, value=5, step=1
            )
            daily_steps = st.number_input(
                "Daily steps", min_value=0, max_value=100000, value=7000, step=100
            )
            disorder_choice = st.selectbox(
                "Sleep disorder", ("None", "Insomnia", "Sleep Apnea", "Other")
            )
            other_disorder = st.text_input("Other sleep disorder")

        submitted = st.form_submit_button(
            "Add record", type="primary", icon=":material/add:"
        )

    if submitted:
        if not occupation.strip():
            st.error("Occupation cannot be empty.")
            return
        if disorder_choice == "Other" and not other_disorder.strip():
            st.error("Enter the sleep disorder, or choose a listed option.")
            return
        if db_operations.get_record_by_id(db_type, int(person_id)) is not None:
            st.error("That person ID already exists. Choose a unique ID.")
            return

        record = {
            "person_id": int(person_id),
            "gender": gender,
            "age": int(age),
            "occupation": occupation.strip(),
            "sleep_duration": float(sleep_duration),
            "quality_of_sleep": float(quality),
            "stress_level": int(stress),
            "daily_steps": int(daily_steps),
            "sleep_disorder": (
                other_disorder.strip() if disorder_choice == "Other" else disorder_choice
            ),
        }
        db_operations.insert_record(db_type, record)
        st.session_state["notice"] = ("success", "Sleep record added successfully.")
        st.rerun()


def show_read_page(db_type: str, records: list[dict]) -> None:
    st.title("Read and filter records")
    st.caption("Search by keyword and combine the available filters.")
    frame = dataframe_from_records(records)

    occupations = sorted(
        {str(value) for value in frame["occupation"].dropna().tolist()}
    ) if not frame.empty else []
    disorders = sorted(
        {str(value) for value in frame["sleep_disorder"].dropna().tolist()}
    ) if not frame.empty else []

    filters = st.columns(5)
    with filters[0]:
        search_text = st.text_input(
            "Keyword search", placeholder="Person ID, gender, occupation, disorder"
        )
    with filters[1]:
        occupation_choice = st.selectbox(
            "Occupation", ["All occupations"] + occupations
        )
    with filters[2]:
        disorder_choice = st.selectbox("Sleep disorder", ["All disorders"] + disorders)
    with filters[3]:
        min_sleep = st.number_input(
            "Minimum sleep hours", min_value=0.0, max_value=24.0, value=0.0, step=0.5
        )
    with filters[4]:
        max_stress = st.number_input(
            "Maximum stress level", min_value=1, max_value=10, value=10, step=1
        )

    results = db_operations.search_and_filter_records(
        db_type,
        search_text=search_text,
        occupation=(
            None if occupation_choice == "All occupations" else occupation_choice
        ),
        disorder=None if disorder_choice == "All disorders" else disorder_choice,
        min_sleep=min_sleep if min_sleep > 0 else None,
        max_stress=max_stress if max_stress < 10 else None,
    )
    if not results:
        st.info("No records match those search terms and filters.")
        return

    st.caption(f"Showing {len(results)} of {len(records)} records")
    st.dataframe(
        dataframe_from_records(results),
        hide_index=True,
        alt="Sleep health records matching the selected filters",
    )


def show_update_page(db_type: str, records: list[dict]) -> None:
    st.title("Update a sleep record")
    if not records:
        st.info("There are no records to update.")
        return

    record_ids = [int(record["person_id"]) for record in records]
    selected_id = st.selectbox("Select person ID", record_ids, key="update_person_id")
    current = db_operations.get_record_by_id(db_type, selected_id)
    if current is None:
        st.info("The selected record is no longer available. Refresh and try again.")
        return

    with st.form("update_record_form_{}".format(selected_id)):
        first, second, third = st.columns(3)
        with first:
            gender = st.selectbox(
                "Gender",
                ("Female", "Male", "Other"),
                index=("Female", "Male", "Other").index(
                    current["gender"]
                    if current["gender"] in ("Female", "Male", "Other")
                    else "Other"
                ),
                key="update_gender_{}".format(selected_id),
            )
            age = st.number_input(
                "Age",
                min_value=1,
                max_value=120,
                value=int(current["age"]),
                key="update_age_{}".format(selected_id),
            )
            occupation = st.text_input(
                "Occupation",
                value=str(current["occupation"]),
                key="update_occupation_{}".format(selected_id),
            )
        with second:
            sleep_duration = st.number_input(
                "Sleep duration (hours)",
                min_value=0.0,
                max_value=24.0,
                value=float(current["sleep_duration"]),
                step=0.1,
                format="%.1f",
                key="update_sleep_{}".format(selected_id),
            )
            quality = st.number_input(
                "Quality of sleep (1–10)",
                min_value=1.0,
                max_value=10.0,
                value=float(current["quality_of_sleep"]),
                step=0.1,
                format="%.1f",
                key="update_quality_{}".format(selected_id),
            )
            stress = st.number_input(
                "Stress level (1–10)",
                min_value=1,
                max_value=10,
                value=int(current["stress_level"]),
                key="update_stress_{}".format(selected_id),
            )
        with third:
            daily_steps = st.number_input(
                "Daily steps",
                min_value=0,
                max_value=100000,
                value=int(current["daily_steps"]),
                step=100,
                key="update_steps_{}".format(selected_id),
            )
            disorder = st.text_input(
                "Sleep disorder",
                value=str(current["sleep_disorder"]),
                key="update_disorder_{}".format(selected_id),
            )
        submitted = st.form_submit_button(
            "Save changes", type="primary", icon=":material/save:"
        )

    if submitted:
        if not occupation.strip():
            st.error("Occupation cannot be empty.")
            return
        updated_record = {
            "gender": gender,
            "age": int(age),
            "occupation": occupation.strip(),
            "sleep_duration": float(sleep_duration),
            "quality_of_sleep": float(quality),
            "stress_level": int(stress),
            "daily_steps": int(daily_steps),
            "sleep_disorder": disorder.strip() or "None",
        }
        if db_operations.update_record(db_type, selected_id, updated_record):
            st.session_state["notice"] = (
                "success",
                "Person ID {} was updated.".format(selected_id),
            )
            st.rerun()
        st.error("The selected record could not be updated.")


def show_delete_page(db_type: str, records: list[dict]) -> None:
    st.title("Delete a sleep record")
    if not records:
        st.info("There are no records to delete.")
        return

    record_ids = [int(record["person_id"]) for record in records]
    selected_id = st.selectbox("Select person ID", record_ids, key="delete_person_id")
    selected_record = db_operations.get_record_by_id(db_type, selected_id)
    if selected_record is None:
        st.info("The selected record is no longer available. Refresh and try again.")
        return

    st.subheader("Record preview")
    st.dataframe(
        dataframe_from_records([selected_record]),
        hide_index=True,
        alt="Selected sleep record to delete",
    )
    confirmed = st.checkbox(
        "Confirm permanent deletion", key="confirm_delete_{}".format(selected_id)
    )
    if st.button(
        "Delete record",
        type="primary",
        icon=":material/delete:",
        disabled=not confirmed,
    ):
        if db_operations.delete_record(db_type, selected_id):
            st.session_state["notice"] = (
                "success",
                "Person ID {} was deleted.".format(selected_id),
            )
            st.rerun()
        st.error("The selected record could not be deleted.")


with st.sidebar:
    st.title("Sleep health DB manager")
    st.markdown("**{}**  \nRegister No: {}  \nClass: {}".format(
        STUDENT_NAME, REGISTER_NUMBER, CLASS_NAME
    ))
    st.divider()
    db_type = st.radio("Database", ("SQLite", "MySQL"), key="database_type")

    connection_error = None
    try:
        db_operations.initialize_database(db_type)
        db_operations.test_connection(db_type)
        current_records = db_operations.fetch_all_records(db_type)
        if not current_records:
            db_operations.seed_from_csv(db_type, limit=15)
            current_records = db_operations.fetch_all_records(db_type)
        st.success("Connected")
    except (db_operations.DatabaseOperationError, ValueError, OSError, KeyError) as error:
        connection_error = error
        current_records = []
        st.error("Disconnected")
        st.caption(str(error))

    if st.button(
        "Reset / Seed from CSV",
        icon=":material/database_upload:",
        disabled=connection_error is not None,
        width="stretch",
    ):
        try:
            seeded_count = db_operations.seed_from_csv(db_type, limit=15)
            st.session_state["notice"] = (
                "success",
                "Database reset with {} CSV records.".format(seeded_count),
            )
            st.rerun()
        except (db_operations.DatabaseOperationError, ValueError, OSError, KeyError) as error:
            st.error("Could not seed the database: {}".format(error))

    st.divider()
    selected_page = st.radio("Navigation", PAGES, key="selected_page")

show_notice()

if connection_error is not None:
    st.title("Sleep Health & Lifestyle Analytics")
    st.warning(
        "Connect to the selected database to use the dashboard. "
        "Check the connection details and try again."
    )
else:
    try:
        if selected_page == "Dashboard":
            show_dashboard(current_records)
        elif selected_page == "Create":
            show_create_page(db_type)
        elif selected_page == "Read":
            show_read_page(db_type, current_records)
        elif selected_page == "Update":
            show_update_page(db_type, current_records)
        else:
            show_delete_page(db_type, current_records)
    except (db_operations.DatabaseOperationError, ValueError, OSError) as error:
        st.error("The requested database operation failed: {}".format(error))

st.divider()
st.caption(
    "MCA411-2 Regular Lab Exercise 10 · Sleep Health & Lifestyle Analytics · "
    "{} | {} | {}".format(STUDENT_NAME, REGISTER_NUMBER, CLASS_NAME)
)
