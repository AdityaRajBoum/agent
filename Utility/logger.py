import os

Start_Sequence = "\033[90m"  # Gray color
End_Sequence = "\033[0m"  # Reset color
def log(text):
     if os.getenv("DEBUG_MODE") == "True":
         print(f"    {Start_Sequence}{text}{End_Sequence}")  # Print in gray color