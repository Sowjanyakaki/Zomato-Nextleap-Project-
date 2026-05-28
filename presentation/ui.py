import os
import streamlit as st
import app.config
from app.orchestrator import RecommendationOrchestrator
from domain.models import BudgetTier

def render_ui():
    st.set_page_config(page_title="Zomato AI Recommendations", page_icon="🍔", layout="wide")
    
    st.title("🍔 AI-Powered Restaurant Recommender")
    st.markdown("Find the best places to eat based on your preferences using our AI recommendation engine!")

    @st.cache_resource
    def get_orchestrator():
        return RecommendationOrchestrator()

    orchestrator = get_orchestrator()

    with st.sidebar:
        st.header("Your Preferences")
        
        location = st.text_input("City or Area *", placeholder="e.g., Bangalore, BTM")
        budget = st.radio("Budget", options=["low", "medium", "high"], index=1)
        
        common_cuisines = [
            "North Indian", "South Indian", "Chinese", "Fast Food", "Mughlai",
            "Desserts", "Continental", "Italian", "Cafe", "Beverages", "Street Food"
        ]
        cuisines = st.multiselect("Cuisines", options=common_cuisines)
        
        min_rating = st.slider("Minimum Rating", min_value=0.0, max_value=5.0, value=3.5, step=0.1)
        tags_text = st.text_input("Additional Preferences", placeholder="e.g., family-friendly, outdoor seating")
        
        # Check API key status
        if not os.environ.get("GROQ_API_KEY"):
            st.warning("GROQ_API_KEY is not set. The app will use mock/fallback mode.")
            
        submit = st.button("Get Recommendations", type="primary", use_container_width=True)

    if submit:
        if not location:
            st.warning("Please enter a City or Area.")
            return

        tags = [t.strip() for t in tags_text.split(",") if t.strip()]
        
        prefs = {
            "location": location,
            "budget_tier": budget,
            "cuisines": cuisines,
            "min_rating": min_rating,
            "additional_tags": tags,
        }

        with st.spinner("Finding the best restaurants for you (Loading data & asking AI)..."):
            try:
                response = orchestrator.get_recommendations(prefs)
            except Exception as e:
                st.error(f"An unexpected error occurred: {e}")
                return
        
        if response.message and not response.recommendations:
            st.error(response.message)
        elif response.recommendations:
            if response.message:
                st.warning(response.message)  # For degraded mode messages

            st.success("Here are your recommendations!")
            
            if response.summary:
                st.info(f"**AI Summary:** {response.summary}")
            
            st.subheader("Top Picks")
            for rec in response.recommendations:
                with st.container():
                    st.markdown(f"### #{rec.rank} {rec.restaurant_name}")
                    cols = st.columns(4)
                    cols[0].metric("Rating", f"{rec.rating} ⭐" if rec.rating else "N/A")
                    cols[1].metric("Cost for Two", f"₹{rec.estimated_cost}" if rec.estimated_cost else "N/A")
                    cols[2].metric("Cuisine", rec.cuisine)
                    st.markdown(f"**Why this place?** {rec.explanation}")
                    st.divider()

if __name__ == "__main__":
    render_ui()
