/* Sample catalog for the isometric visualization. No ROMs or launch commands. */
(function (root) {
  'use strict';
  const base = 'isometric-assets/games/';
  const catalog = {
    genres: [
      { id: 'classics', name: 'Classics', color: '#ffd06b', subtitle: 'High scores and one more credit.' },
      { id: 'action', name: 'Action', color: '#ff70be', subtitle: 'Fighters, shooters, and fast reflexes.' },
      { id: 'platformers', name: 'Platformers', color: '#9d8bff', subtitle: 'Jump in. Find another route.' },
      { id: 'adventure', name: 'Adventure', color: '#64dcd8', subtitle: 'Explore worlds across every system.' },
      { id: 'simulation', name: 'Simulation', color: '#91d78b', subtitle: 'Build, grow, and play at your own pace.' }
    ],
    systems: [
      { id: 'arcade', name: 'Arcade', color: '#ff70be', subtitle: 'Coin-op classics' },
      { id: 'snes', name: 'SNES', color: '#b296ff', subtitle: '16-bit favorites' },
      { id: 'steam', name: 'Steam', color: '#67e5d8', subtitle: 'Modern favorites' }
    ],
    games: [
      { id: 'pac-man', name: 'Pac-Man', systemId: 'arcade', year: 1980,
        players: '1–2 players', playersDetail: 'Alternating turns', genre: 'Maze chase',
        description: 'Clear the maze, dodge the ghosts, and turn the tables with a power pellet. A familiar chase built around one more high score.',
        art: base + 'pac-man.webp' },
      { id: 'galaga', name: 'Galaga', systemId: 'arcade', year: 1981,
        players: '1–2 players', playersDetail: 'Alternating turns', genre: 'Space shooter',
        description: 'Hold your ground against diving alien formations. Rescue a captured fighter to double your firepower and chase the perfect challenge stage.',
        art: base + 'galaga.webp' },
      { id: 'street-fighter-ii', name: 'Street Fighter II', systemId: 'arcade', year: 1991,
        players: '1–2 players', playersDetail: 'Head-to-head', genre: 'Fighting',
        description: 'Pick a world warrior and step into a head-to-head bout. Distinct fighting styles, special moves, and a six-button control panel define this arcade classic.',
        art: base + 'street-fighter-ii.webp' },
      { id: 'metal-slug', name: 'Metal Slug', systemId: 'arcade', year: 1996,
        players: '1–2 players', playersDetail: 'Simultaneous co-op', genre: 'Run and gun',
        description: 'Run, jump, and blast through hand-drawn battlefields. Rescue prisoners, collect weapons, and climb into the little tank that gives the game its name.',
        art: base + 'metal-slug.webp' },
      { id: 'super-mario-world', name: 'Super Mario World', systemId: 'snes', year: 1990,
        players: '1–2 players', playersDetail: 'Alternating turns', genre: 'Platformer',
        description: 'Explore Dinosaur Land with Mario, Luigi, and Yoshi. Secret exits, branching routes, and a cape turn a simple journey into a map full of discoveries.',
        art: base + 'super-mario-world.webp' },
      { id: 'super-metroid', name: 'Super Metroid', systemId: 'snes', year: 1994,
        players: '1 player', playersDetail: 'Single-player', genre: 'Exploration adventure',
        description: 'Return to planet Zebes as Samus Aran. Explore interconnected caverns, recover new abilities, and follow the trail of a stolen Metroid.',
        art: base + 'super-metroid.webp' },
      { id: 'donkey-kong-country', name: 'Donkey Kong Country', systemId: 'snes', year: 1994,
        players: '1–2 players', playersDetail: 'Alternating / tag-team', genre: 'Platformer',
        description: 'Join Donkey Kong and Diddy Kong on a jungle journey to recover their banana hoard, with barrel cannons, mine carts, and animal companions along the way.',
        art: base + 'donkey-kong-country.webp' },
      { id: 'a-link-to-the-past', name: 'The Legend of Zelda: A Link to the Past', shortName: 'A Link to the Past', systemId: 'snes', year: 1991,
        players: '1 player', playersDetail: 'Single-player', genre: 'Action adventure',
        description: 'Travel between two versions of Hyrule, discover dungeon tools, and solve a world of interconnected puzzles on Link’s quest to confront Ganon.',
        art: base + 'a-link-to-the-past.webp' },
      { id: 'hades', name: 'Hades', systemId: 'steam', year: 2020,
        players: '1 player', playersDetail: 'Single-player', genre: 'Action roguelike',
        description: 'Fight your way out of the Greek underworld as Zagreus. Each escape attempt brings new weapons, divine gifts, and conversations with its inhabitants.',
        art: base + 'hades.webp' },
      { id: 'hollow-knight', name: 'Hollow Knight', systemId: 'steam', year: 2017,
        players: '1 player', playersDetail: 'Single-player', genre: 'Exploration adventure',
        description: 'Descend into Hallownest, a ruined kingdom beneath the surface. Find paths through hand-drawn caverns, meet unusual travelers, and test your skill against its guardians.',
        art: base + 'hollow-knight.webp' },
      { id: 'cuphead', name: 'Cuphead', systemId: 'steam', year: 2017,
        players: '1–2 players', playersDetail: 'Local co-op', genre: 'Run and gun',
        description: 'Face a parade of elaborate bosses in a world inspired by 1930s animation. Play as Cuphead, or bring Mugman along for local cooperative battles.',
        art: base + 'cuphead.webp' },
      { id: 'stardew-valley', name: 'Stardew Valley', systemId: 'steam', year: 2016,
        players: '1–8 players', playersDetail: 'PC online co-op; up to 4 split-screen', genre: 'Farming and life sim',
        description: 'Make a new home on an overgrown farm. Grow crops, go fishing, explore the mines, and get to know the people of Pelican Town at your own pace.',
        art: base + 'stardew-valley.webp' }
    ]
  };
  // Fill the visual floor plan without inventing additional games or downloading artwork.
  // Every reused cabinet is marked as a layout sample in the proximity/detail UI.
  const genreByGame = {
    'pac-man':'classics','galaga':'classics','street-fighter-ii':'action','metal-slug':'action',
    'super-mario-world':'platformers','donkey-kong-country':'platformers','super-metroid':'adventure','a-link-to-the-past':'adventure',
    'hades':'action','cuphead':'action','hollow-knight':'adventure','stardew-valley':'simulation'
  };
  for (const game of catalog.games) game.genreId = genreByGame[game.id];
  // A mixed row highlights the different controls and cabinet shapes.
  for (const [id,name,genre] of [
    ['paper','Paperboy','Arcade'],['pong','Pong','Arcade'],
    ['ms','Ms. Pac-Man','Maze chase'],['break','Breakout','Arcade'],
    ['bubble','Puzzle Bobble','Puzzle'],['jam','NBA Jam','Sports'],
    ['tetris','Tetris','Puzzle'],['fix','Fix It Felix Jr.','Arcade']
  ]) {
    catalog.games.push({id,name,genre,genreId:'classics',systemId:'arcade',
      description:'Sample cabinet. Walk up to the controls and try the title selector.',
      art:'isometric-assets/marquees/'+id+'.webp'});
  }
  const originals = catalog.games;
  catalog.games = catalog.genres.flatMap(genre => catalog.systems.flatMap(system => {
    const games = originals.filter(game => game.systemId === system.id && game.genreId === genre.id);
    if (!games.length) return [];
    const samples = Array.from({ length: 12-games.length }, (_, index) => {
      const source = games[index % games.length];
      return { ...source, id: 'layout-' + genre.id + '-' + system.id + '-' + (index + 1),
        name: source.name + ' · Layout sample ' + (index + 1),
        shortName: source.shortName || source.name,
        synthetic: true, demoLabel: 'Layout sample',
        description: 'Layout sample reusing ' + source.name + ' artwork to demonstrate cabinet rows and aisles. ' + source.description };
    });
    return [...games, ...samples];
  }));
  root.ARCADE_CATALOG = catalog;
  if (typeof module !== 'undefined' && module.exports) module.exports = catalog;
}(typeof window !== 'undefined' ? window : globalThis));
