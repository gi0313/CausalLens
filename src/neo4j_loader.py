from neo4j import GraphDatabase
import pandas as pd

#Connections
URI = "neo4j://127.0.0.1:7687"
AUTH = ("neo4j", "Password123")
driver = GraphDatabase.driver(URI, auth=AUTH)

def create_engine_and_run(tx, engine_id, cycle):
    #query using ASCII art ( )-[:VERB]->( )
    query = """
    MERGE (e:Engine {id: $engine_id})
    MERGE (r:EngineRun {id: $engine_id + '_cycle_' + toString($cycle), cycle: $cycle})
    MERGE (e)-[:HAS_RUN]->(r)
    """
    tx.run(query, engine_id=engine_id, cycle=cycle)

#Test the connection by inserting Engine, Cycle
with driver.session() as session:
    session.execute_write(create_engine_and_run, 1, 1)
    print("Graph nodes created successfully!")