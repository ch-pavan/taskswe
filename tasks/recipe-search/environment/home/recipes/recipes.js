// Add new recipes at the end. Some are only a name so far.
const recipes = [
  {
    name: "Grandma's plum cake",
    category: "Baking",
  },
  {
    name: "Greek salad",
    category: "Salads",
    minutes: 15,
    ingredients: [
      "200 g feta cheese",
      "1 cucumber",
      "4 tomatoes",
      "20 olives",
    ],
    steps: [
      "Cut everything into big pieces.",
      "Crumble oregano on top.",
    ],
  },
  {
    name: "Chicken soup",
    category: "Soups",
    minutes: 90,
    ingredients: [
      "1 chicken",
      "3 carrots",
      "100 g rice",
      "1 bunch parsley",
    ],
    steps: [
      "Cover with cold water and simmer slowly.",
      "Take the meat off the bones.",
      "Cook the rest in the broth.",
    ],
  },
  {
    name: "Potato soup",
    category: "Soups",
    minutes: 40,
    ingredients: [
      "800 g potatoes",
      "1 leek",
      "1 l vegetable stock",
      "100 g creme fraiche",
    ],
    steps: [
      "Cook the potatoes and the leek in the stock.",
      "Blend until smooth.",
      "Serve with toast.",
    ],
  },
  {
    name: "Chickpea curry (hot)",
    category: "Mains",
    minutes: 35,
    ingredients: [
      "2 tins chickpeas",
      "400 g tomatoes",
      "2 green chillies",
      "1 tsp garam masala",
    ],
    steps: [
      "Fry the spices.",
      "Add the rest and simmer.",
      "For a mild one, leave out the seeds.",
    ],
  },
  {
    name: "Lentil soup",
    category: "Soups",
    minutes: 50,
    ingredients: [
      "250 g brown lentils",
      "2 carrots",
      "1 celery stick",
      "1 tbsp vinegar",
    ],
    steps: [
      "Simmer everything for 40 minutes.",
      "Add the vinegar at the end.",
      "It tastes better the next day, with sausages.",
    ],
  },
  {
    name: "Jalapeño poppers",
    category: "Snacks",
    minutes: 35,
    ingredients: [
      "12 jalapeños",
      "200 g cream cheese",
      "80 g breadcrumbs",
    ],
    steps: [
      "Halve and scrape out.",
      "Fill and press on the crumbs.",
      "Bake until golden.",
    ],
  },
  {
    name: "Crème brûlée",
    category: "Desserts",
    minutes: 60,
    ingredients: [
      "500 ml cream",
      "5 egg yolks",
      "100 g sugar",
      "1 vanilla pod",
    ],
    steps: [
      "Warm the cream with the vanilla.",
      "Stir in the yolks and the sugar.",
      "Bake in a water bath for 40 minutes, then chill overnight.",
      "Burn sugar on top with a torch.",
    ],
  },
  {
    name: "Rice pudding",
    category: "Desserts",
    minutes: 45,
    ingredients: [
      "150 g pudding rice",
      "1 l milk",
      "1 cinnamon stick",
      "50 g sugar",
    ],
    steps: [
      "Simmer and stir often.",
      "Serve with cherries.",
    ],
  },
  {
    name: "Banana bread",
    category: "Baking",
    minutes: 70,
    ingredients: [
      "3 ripe bananas",
      "250 g flour",
      "100 g walnuts",
      "2 eggs",
    ],
    steps: [
      "Mash the fruit.",
      "Mix quickly and bake for an hour.",
      "Eat the end slice warm with butter.",
    ],
  },
  {
    name: "Black bean chili",
    category: "Mains",
    minutes: 55,
    ingredients: [
      "2 tins black beans",
      "400 g tomatoes",
      "1 jalapeno",
      "1 square dark chocolate",
    ],
    steps: [
      "Fry the onion slowly.",
      "Add the tins and simmer.",
      "Stir in the last square at the end.",
    ],
  },
  {
    name: "Pumpkin soup",
    category: "Soups",
    minutes: 45,
    ingredients: [
      "1 hokkaido pumpkin",
      "1 onion",
      "200 ml coconut milk",
      "1 piece ginger",
    ],
    steps: [
      "Roast first for more taste.",
      "Blend and season.",
      "Add seeds and a little chilli oil.",
    ],
  },
  {
    name: "Apple strudel",
    category: "Desserts",
    minutes: 90,
    ingredients: [
      "1 kg apples",
      "80 g raisins",
      "100 g butter",
      "1 pack filo pastry",
    ],
    steps: [
      "Soak the raisins.",
      "Roll up with a towel.",
      "Serve with vanilla sauce.",
    ],
  },
  {
    name: "Lemon tart",
    category: "Desserts",
    minutes: 75,
    ingredients: [
      "200 g flour",
      "120 g butter",
      "4 lemons",
      "4 eggs",
      "150 g crème fraîche",
    ],
    steps: [
      "Rest the dough in the fridge.",
      "Mix the filling.",
      "Bake until it only wobbles in the middle.",
    ],
  },
  {
    name: "Chocolate mousse",
    category: "Desserts",
    minutes: 25,
    ingredients: [
      "200 g dark chocolate",
      "4 eggs",
      "1 pinch salt",
    ],
    steps: [
      "Melt slowly.",
      "Fold in the whites.",
      "Chill for 4 hours, with whipped cream if you like.",
    ],
  },
  {
    name: "Sourdough bread",
    category: "Baking",
    minutes: 1440,
    ingredients: [
      "500 g bread flour",
      "350 g water",
      "100 g starter",
      "10 g salt",
    ],
    steps: [
      "Fold four times.",
      "Leave in the fridge overnight.",
      "Bake in a hot pot with the lid on.",
    ],
  },
];
