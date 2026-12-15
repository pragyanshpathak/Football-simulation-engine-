from stadium.colors import Colors

# A new file to define the stadium components that can be attached or detached.
# This will allow for a more modular and customizable stadium-building experience.

# The base class for all stadium components
class Component:
    def __init__(self, name, level=1):
        self.name = name
        self.level = level

    def display(self):
        return f"{self.name} (Level {self.level})"

# A stand is a component that holds seats for spectators.
class Stand(Component):
    def __init__(self, name, level, capacity, shape):
        super().__init__(name, level)
        self.capacity = capacity
        self.shape = shape

    def display(self):
        return f"{self.name} (Level {self.level}, Capacity: {self.capacity}, Shape: {self.shape})"

# A roof is a component that covers the stadium.
class Roof(Component):
    def __init__(self, name, level, style):
        super().__init__(name, level)
        self.style = style

    def display(self):
        return f"{self.name} (Level {self.level}, Style: {self.style})"

# A lighting system is a component that illuminates the stadium.
class Lighting(Component):
    def __init__(self, name, level, brightness):
        super().__init__(name, level)
        self.brightness = brightness

    def display(self):
        return f"{self.name} (Level {self.level}, Brightness: {self.brightness})"

# A scoreboard is a component that displays the score and other information.
class Scoreboard(Component):
    def __init__(self, name, level, size):
        super().__init__(name, level)
        self.size = size

    def display(self):
        return f"{self.name} (Level {self.level}, Size: {self.size})"