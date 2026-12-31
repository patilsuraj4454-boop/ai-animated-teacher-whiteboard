"""Built-in lesson templates.

Each topic is a hand-written pedagogy script: an opening hook, build-up
steps that each pair narration with a diagram kind the dashboard knows
how to animate, a Socratic question per step, a simpler re-explanation
used when a quiz answer is wrong, and quiz questions tied to steps.
"""
from __future__ import annotations

# step tuple: (title, narration, simple, diagram, key_terms, socratic, notes)
TOPICS: dict[str, dict] = {
    "backpropagation": {
        "title": "Backpropagation in a Neural Network",
        "aliases": ["backprop", "neural network training", "gradient descent network"],
        "steps": [
            ("A network that guesses",
             "A neural network is layers of simple units. Each connection has a "
             "weight: a number saying how much the next unit should listen. "
             "Feed in an input and signals flow forward, layer by layer, until "
             "the last layer makes a guess.",
             "Think of a team passing notes. Each person decides how much to "
             "trust each note — that trust level is the weight.",
             "neural", ["weight", "layer", "forward pass"],
             "If every weight were zero, what would the network output?",
             ["input -> hidden -> output", "signal = sum(weight x input)"]),
            ("Measuring the mistake",
             "We compare the guess with the correct answer. The gap between "
             "them is the loss: one number that says how wrong the network is. "
             "Training means making that number smaller.",
             "Like archery: the loss is how far the arrow landed from the bullseye.",
             "neural", ["loss", "error", "prediction"],
             "Why do we need a single number for 'how wrong' instead of a description?",
             ["loss = (guess - answer)^2", "smaller loss = better"]),
            ("Blame flows backwards",
             "Backpropagation asks, for every weight: if I nudge you a little, "
             "does the loss go up or down, and by how much? That sensitivity is "
             "the gradient. The chain rule lets us compute it layer by layer, "
             "backwards from the output.",
             "If the team answer was wrong, we ask each person: how much did "
             "your note contribute to the mistake?",
             "neural", ["gradient", "chain rule", "backpropagation"],
             "Why compute blame backwards instead of guessing each weight's effect?",
             ["gradient = dLoss/dWeight", "chain rule, layer by layer"]),
            ("Small steps downhill",
             "Each weight moves a small step against its gradient — downhill on "
             "the loss surface. The step size is the learning rate: too big and "
             "we overshoot, too small and learning crawls.",
             "Walking down a foggy hill: feel the slope with your foot, take a "
             "small step downhill, repeat.",
             "flow", ["learning rate", "gradient descent", "update"],
             "What happens if the learning rate is ten times too large?",
             ["weight -= learning_rate x gradient"]),
            ("Repeat until it clicks",
             "Forward pass, loss, backward pass, update — repeated over many "
             "examples. Gradually the weights settle into values that make good "
             "guesses on data the network has never seen.",
             "Practice rounds: guess, check, adjust, guess again — thousands of times.",
             "neural", ["epoch", "training", "generalisation"],
             "Why train on many examples instead of memorising one?",
             ["epoch = one pass over all data"]),
        ],
        "quiz": [
            (1, "What does the loss measure?",
             ["How fast the network runs", "How wrong the guess is",
              "How many layers there are", "The size of the input"], 1,
             "The loss is a single number for the gap between guess and answer."),
            (2, "Backpropagation computes, for each weight…",
             ["Its colour", "How changing it affects the loss",
              "A random new value", "The correct answer"], 1,
             "That sensitivity is the gradient, found with the chain rule."),
            (3, "A learning rate that is far too large will usually…",
             ["Overshoot and make the loss bounce or grow",
              "Always learn faster", "Freeze the weights",
              "Remove the need for data"], 0,
             "Big steps jump over the valley instead of settling into it."),
            (0, "In the forward pass, signals move…",
             ["From output to input", "Only inside one layer",
              "From input through layers to the output", "Nowhere"], 2,
             "Inputs flow forward layer by layer until the output guess."),
        ],
    },
    "dbms normalization": {
        "title": "Database Normalization (1NF to 3NF)",
        "aliases": ["normalization", "normalisation", "dbms", "normal forms"],
        "steps": [
            ("One messy table",
             "Imagine one orders table holding customer name, customer city, "
             "product names in a comma list, and prices. The same fact is "
             "repeated on many rows, so updating it in one place and missing "
             "another creates contradictions — update anomalies.",
             "One giant notebook page where the same address is copied fifty "
             "times. Change it once, forget the other forty-nine.",
             "table-split", ["redundancy", "update anomaly", "table"],
             "What goes wrong when a customer's city changes in this table?",
             ["repeated facts = risk"]),
            ("First normal form: atomic values",
             "1NF says every cell holds one atomic value and each row is "
             "identifiable. The comma list of products becomes one row per "
             "product. No repeating groups, no lists hiding inside cells.",
             "One fact per box. A shopping list becomes separate lines.",
             "table-split", ["1NF", "atomic value", "primary key"],
             "Why is 'pen, pencil, ruler' in one cell a problem for queries?",
             ["1NF: atomic cells, key per row"]),
            ("Second normal form: full key dependence",
             "In 2NF, every non-key column must depend on the whole primary "
             "key, not part of it. If the key is (order, product), the customer "
             "name depends only on the order — so it moves to its own orders table.",
             "Facts about the order live with the order; facts about each item "
             "live with the item.",
             "table-split", ["2NF", "partial dependency", "composite key"],
             "Which columns depend on only part of a composite key here?",
             ["2NF: no partial dependencies"]),
            ("Third normal form: no transitive dependence",
             "3NF removes transitive dependencies: a column depending on "
             "another non-key column. Customer city depends on the customer, "
             "not on the order, so customers get their own table and orders "
             "just reference them.",
             "The city belongs to the person, not to each parcel they send.",
             "table-split", ["3NF", "transitive dependency", "foreign key"],
             "If city depends on customer and customer on order, where should city live?",
             ["3NF: non-key depends only on the key"]),
            ("The payoff",
             "Now each fact is stored once. Updates touch one row, deletes do "
             "not erase unrelated facts, and joins reassemble the full picture "
             "when we query. Normalization trades a little read effort for "
             "consistency.",
             "Many small, tidy index cards instead of one messy page — each "
             "fact written exactly once.",
             "flow", ["consistency", "join", "integrity"],
             "What do we give up, and what do we gain, by splitting tables?",
             ["store once, join to read"]),
        ],
        "quiz": [
            (1, "1NF requires that each cell contains…",
             ["A comma-separated list", "One atomic value",
              "At least two values", "Only numbers"], 1,
             "Atomic values: no lists or repeating groups inside a cell."),
            (2, "A partial dependency is when a column depends on…",
             ["The whole key", "Only part of a composite key",
              "No key at all", "Another table's key"], 1,
             "2NF removes exactly those partial dependencies."),
            (3, "3NF removes which kind of dependency?",
             ["Key dependency", "Transitive dependency",
              "Foreign keys", "All dependencies"], 1,
             "Non-key columns must depend on the key, not on other non-key columns."),
            (0, "Storing the same fact on many rows mainly risks…",
             ["Faster queries", "Update anomalies and contradictions",
              "Smaller tables", "Better security"], 1,
             "Miss one copy during an update and the data contradicts itself."),
        ],
    },
    "newton's laws": {
        "title": "Newton's Laws of Motion",
        "aliases": ["newtons laws", "newton laws", "laws of motion", "newton"],
        "steps": [
            ("First law: things keep doing what they do",
             "An object stays at rest, or keeps moving in a straight line at "
             "constant speed, unless a net force acts on it. This reluctance "
             "to change is inertia, and mass measures how much of it there is.",
             "A hockey puck on perfect ice would glide forever. It is friction, "
             "a force, that eventually stops real pucks.",
             "force", ["inertia", "net force", "mass"],
             "Why do you lurch forward when a bus brakes suddenly?",
             ["no net force -> no change in velocity"]),
            ("Second law: force, mass, acceleration",
             "Net force equals mass times acceleration: F = ma. Double the "
             "force and acceleration doubles; double the mass and the same "
             "force accelerates it half as much.",
             "Pushing an empty trolley versus a loaded one: same push, very "
             "different response.",
             "force", ["F = ma", "acceleration", "newton"],
             "A 2 kg object accelerates at 3 m/s^2. What net force acts on it?",
             ["F = m x a", "1 N = 1 kg m/s^2"]),
            ("Third law: pairs of forces",
             "For every action there is an equal and opposite reaction. When "
             "you push the wall, the wall pushes you back with the same force. "
             "The pair acts on two different objects, so they never cancel out "
             "on one body.",
             "A rocket pushes gas backwards; the gas pushes the rocket forwards.",
             "force", ["action-reaction", "force pair"],
             "If forces come in equal pairs, how does anything ever move?",
             ["pairs act on different objects"]),
            ("Putting it together",
             "Free-body diagrams turn these laws into a method: isolate one "
             "object, draw every force on it, add them up, and F = ma gives the "
             "acceleration. Most mechanics problems are this routine in disguise.",
             "One object, all its arrows, add them up — that is the whole recipe.",
             "flow", ["free-body diagram", "resultant force"],
             "What is the first step in analysing any motion problem?",
             ["isolate, draw forces, sum, apply F = ma"]),
        ],
        "quiz": [
            (0, "A moving object with no net force on it will…",
             ["Slow down and stop", "Keep the same velocity",
              "Speed up", "Turn in a circle"], 1,
             "First law: velocity only changes when a net force acts."),
            (1, "With F = ma, doubling the mass at the same force…",
             ["Doubles acceleration", "Halves acceleration",
              "Leaves acceleration unchanged", "Stops the object"], 1,
             "Acceleration is F/m, so twice the mass means half the acceleration."),
            (2, "Action-reaction pairs do not cancel because they…",
             ["Are unequal", "Act on different objects",
              "Act at different times", "Are both friction"], 1,
             "Each force of the pair acts on a different body."),
            (1, "A net force of 10 N on a 2 kg mass gives acceleration…",
             ["20 m/s^2", "5 m/s^2", "0.2 m/s^2", "12 m/s^2"], 1,
             "a = F/m = 10/2 = 5 m/s^2."),
        ],
    },
}


def find_topic(query: str) -> tuple[str, dict] | None:
    """Match a free-text topic query to a built-in template, if any."""
    normalised = " ".join(query.lower().replace("’", "'").split())
    for key, topic in TOPICS.items():
        names = [key, topic["title"].lower(), *topic["aliases"]]
        if any(name in normalised or normalised in name for name in names):
            return key, topic
    return None


def topic_names() -> list[str]:
    return [topic["title"] for topic in TOPICS.values()]
