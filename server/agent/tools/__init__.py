
from agent.tools.calculate import calculate_tool
from agent.tools.date_time import date_time_tool
from agent.tools.dice import roll_dice_tool
from agent.tools.search_web import search_web_tool
from agent.tools.tool import Tool
from agent.tools.weather import weather_tool

# All tools the agent can use
TOOLS: dict[str, Tool] = {
    tool.name: tool
    for tool in [
        calculate_tool,
        date_time_tool,
        roll_dice_tool,
        search_web_tool,
        weather_tool,
    ]
}
