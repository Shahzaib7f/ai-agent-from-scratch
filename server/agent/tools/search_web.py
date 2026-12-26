from google import genai
from google.genai import errors, types
from pydantic import BaseModel, Field

from agent.tools.tool import Tool


class SearchWebArgs(BaseModel):
    query: str = Field(
        min_length=1,
        description="The topic or question to search for on the internet",
    )


def search_web(args: SearchWebArgs) -> str:
    client = genai.Client()
    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=f"Search the web for: {args.query.strip()}",
            config=types.GenerateContentConfig(
                tools=[types.Tool(google_search=types.GoogleSearch())],
            ),
        )
    except errors.APIError as error:
        return f"Web search failed: {error}"

    return response.text or "Web search returned no results."


search_web_tool = Tool(
    name="search_web",
    description=(
        "Search the internet for current or external information. Use a concise "
        "search query and summarize the relevant results."
    ),
    args=SearchWebArgs,
    execute=search_web,
)
