import streamlit as st
import altair as alt
import time
import sys
import os

sys.path.insert(0, os.getcwd())
#sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from fd001_loader import load_fd001
from semantic_mapper import map_engine

st.set_page_config(page_title = "CausalLens Dashboard", page_icon = "🚀")

#Title and description
st.title("Turbofan Engine Diagnostic Dashboard")
st.write("This is the frontend UI for our senior project.")

df = load_fd001(filename='data/train_FD001.txt')

#Let the user pick an engine
engine_list = df['engine_id'].unique()
selected_engine = st.selectbox("Select an Engine:", engine_list)


st.subheader(f"Sensor Degradation for Engine {selected_engine}")
#Filter data for just that engine
engine_data = df[df['engine_id'] == selected_engine]

#Interactive line chart (e.g., plotting Sensor 2 over time)
# C-MAPSS standard: time_cycle is the X-axis
chart = alt.Chart(engine_data).mark_line().encode(
    x='cycle',
    y=alt.Y('lpc_exit_temperature', scale=alt.Scale(zero=False)) 
)

#Altair chart
st.altair_chart(chart, use_container_width=True)

st.divider()
st.subheader("Semantic Knowledge Graph")

# The button triggers the block
if st.button("Build Graph for Selected Engine"):
    
    with st.spinner("Translating time-series data into RDF triples..."):
        knowledge_graph = map_engine(engine_data)
        st.success(f"Success! The Knowledge Graph was built with {len(knowledge_graph)} physical relationships.")
        
    # IN THE IF BLOCK: The query runs immediately after the graph is built
    query = """
        PREFIX causal: <http://www.semanticweb.org/zainabalemara/ontologies/2026/9/untitled-ontology-3/>
        SELECT ?cycleNum ?val
        WHERE {
            ?cycle a causal:CycleRecord ;
                   causal:cycleNumber ?cycleNum ;
                   causal:hasReading ?reading .
            ?reading causal:sensorValue ?val .
        }
        ORDER BY ?cycleNum
        LIMIT 5
    """
    
    results = knowledge_graph.query(query)
    
    st.write("**Extracted from the Semantic Graph:**")
    for row in results:
        st.write(f"Cycle {row.cycleNum}: Sensor Value = {row.val}")
