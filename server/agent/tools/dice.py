
import random

from pydantic import BaseModel, Field

from agent.tools.tool import Tool


# Define the arguments required by our dice tool
class RollDiceArgs(BaseModel):
    sides: int = Field(
        description="The number of sides on the dice"
    )


# Function that actually rolls the dice
def roll_dice(args: RollDiceArgs) -> str:
    result = random.randint(1, args.sides)
    return str(result)


# Register the dice tool
roll_dice_tool = Tool(
    name="roll_dice",
    description="Roll a dice and return a random number between 1 and the given number of sides.",
    args=RollDiceArgs,
    execute=roll_dice,
)
