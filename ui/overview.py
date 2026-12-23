
import streamlit as st


def navigate_to(page):
    st.session_state["main_navigation"] = page


def render_workspace_card(
    icon,
    title,
    description,
    color,
    page
):

    with st.container(border=True):

        st.markdown(
            f"""
            <div style="
                width: 48px;
                height: 48px;
                border-radius: 12px;
                background: {color}18;
                color: {color};
                display: flex;
                align-items: center;
                justify-content: center;
                font-size: 24px;
                margin-bottom: 16px;
            ">
                {icon}
            </div>

            <div style="
                font-size: 19px;
                font-weight: 600;
                margin-bottom: 8px;
            ">
                {title}
            </div>

            <div style="
                color: #94A3B8;
                font-size: 14px;
                line-height: 1.6;
                min-height: 68px;
                margin-bottom: 12px;
            ">
                {description}
            </div>
            """,
            unsafe_allow_html=True
        )

        st.button(
            "Open workspace →",
            key=f"overview_open_{page}",
            on_click=navigate_to,
            args=(page,),
            use_container_width=True
        )


def render_system_card(health, ranking_stats):

    with st.container(border=True):

        st.markdown(
            """
            <div style="
                width: 48px;
                height: 48px;
                border-radius: 12px;
                background: #818CF818;
                display: flex;
                align-items: center;
                justify-content: center;
                font-size: 24px;
                margin-bottom: 16px;
            ">
                🗄️
            </div>

            <div style="
                font-size: 19px;
                font-weight: 600;
                margin-bottom: 8px;
            ">
                System Status
            </div>
            """,
            unsafe_allow_html=True
        )

        if health:
            st.markdown("🟢 Backend connected")
        else:
            st.markdown("🔴 Backend unavailable")

        if ranking_stats is not None:

            ranked = ranking_stats.get(
                "ranked_jobs", 0
            )

            st.caption(
                f"{ranked:,} jobs with stored rankings"
            )

        else:

            st.caption("Ranking statistics unavailable")

        st.button(
            "Refresh dashboard",
            key="overview_refresh",
            use_container_width=True
        )


def render_overview(
    api_request,
    get_resumes,
    health
):

    resumes = get_resumes()

    applications_response = api_request(
        "GET",
        "/applications"
    )

    if isinstance(applications_response, dict):

        applications = applications_response.get(
            "applications", []
        )

    elif isinstance(applications_response, list):

        applications = applications_response

    else:

        applications = []

    ranking_stats = api_request(
        "GET",
        "/rankings/stats"
    )

    stored_jobs = (
        health.get("stored_jobs", 0)
        if health
        else None
    )

    interviews = sum(
        app.get("status") == "interviewing"
        for app in applications
    )


    # Page header

    st.caption("YOUR PERSONAL CAREER PLATFORM")

    st.title("Your career workspace")

    st.markdown(
        "Discover opportunities, build your profile "
        "and manage your job search."
    )

    # Live metrics

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Opportunities",
        f"{stored_jobs:,}"
        if stored_jobs is not None
        else "Unavailable"
    )

    col2.metric(
        "Available resumes",
        len(resumes)
    )

    col3.metric(
        "Tracked jobs",
        len(applications)
        if applications_response is not None
        else "Unavailable"
    )

    col4.metric(
        "Interviews",
        interviews
        if applications_response is not None
        else "Unavailable"
    )

    st.divider()

    # Workspace navigation

    st.subheader("Explore your workspace")

    st.caption(
        "Choose what you want to accomplish today."
    )

    col1, col2, col3 = st.columns(3, gap="medium")

    with col1:

        render_workspace_card(
            icon="🤖",
            title="AI Assistant",
            description=(
                "Ask about a selected role, "
                "job recommendations and answers "
                "to your questions."
            ),
            color="#A78BFA",
            page="AI Assistant"
        )

    with col2:

        render_workspace_card(
            icon="🔍",
            title="Job Explorer",
            description=(
                "Browse opportunities, discover "
                "personalized matches and filter "
                "jobs by your preferences."
            ),
            color="#60A5FA",
            page="Job Explorer"
        )

    with col3:

        render_workspace_card(
            icon="📄",
            title="Resume Intelligence",
            description=(
                "Explore sample resumes, "
                "compare candidate skills and "
                "identify skill gaps."
            ),
            color="#2DD4BF",
            page="Resume Intelligence"
        )

    col4, col5, col6 = st.columns(3, gap="medium")

    with col4:

        render_workspace_card(
            icon="✍️",
            title="Application Workspace",
            description=(
                "Generate tailored resume suggestions, "
                "cover letters and interview "
                "preparation materials."
            ),
            color="#FBBF24",
            page="Application Workspace"
        )

    with col5:

        render_workspace_card(
            icon="📋",
            title="Application Tracker",
            description=(
                "Organize saved opportunities, "
                "track applications and manage "
                "your interview progress."
            ),
            color="#F472B6",
            page="Application Tracker"
        )

    with col6:

        render_system_card(
            health,
            ranking_stats
        )

    st.divider()

    st.caption(
        "JobPilot AI · Discover. Prepare. Apply."
    )
