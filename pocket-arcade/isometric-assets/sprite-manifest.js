/* Generated sprite assets. Coordinates are source pixels, quads TL,TR,BR,BL. */
window.ARCADE_SPRITES = {
  cabinets: {
    arcade: {
      src: "isometric-assets/sprites/cabinet-arcade.png", width: 1254, height: 1254,
      anchor: [590, 1060], bounds: [196, 16, 953, 1239],
      side: [[754, 371], [902, 296], [902, 1011], [754, 1091]],
      screen: [[450, 380], [666, 486], [609, 688], [385, 584]],
      marquee: [[356, 180], [679, 340], [679, 416], [356, 259]],
      footprint: [[250,1060],[580,1225],[938,1035],[608,870]]
    },
    snes: {
      src: "isometric-assets/sprites/cabinet-snes.png", width: 1254, height: 1254,
      anchor: [590, 1060], bounds: [193, 12, 952, 1239],
      side: [[752, 368], [916, 285], [916, 1014], [752, 1101]],
      screen: [[449, 380], [667, 486], [609, 688], [385, 584]],
      marquee: [[356, 180], [679, 340], [679, 416], [356, 259]],
      footprint: [[250,1060],[580,1225],[938,1035],[608,870]]
    },
    steam: {
      src: "isometric-assets/sprites/cabinet-steam.png", width: 1254, height: 1254,
      anchor: [590, 1060], bounds: [194, 14, 958, 1240],
      side: [[754, 371], [902, 296], [902, 1011], [754, 1091]],
      screen: [[450, 380], [666, 486], [609, 688], [385, 584]],
      marquee: [[356, 180], [679, 340], [679, 416], [356, 259]],
      footprint: [[250,1060],[580,1225],[938,1035],[608,870]]
    }
  },
  player2: {
    src: "isometric-assets/sprites/visitor-two-sheet.png", width: 1254, height: 1254,
    cols: 4, rows: 4, frames: 4, frameWidth: 313.5, frameHeight: 313.5,
    facings: ["SW", "SE", "NW", "NE"], anchor: [0.5, 0.965],
    idleFrame: 0, walkFrames: [1, 2, 3, 2], fps: 7
  },
  player: {
    src: "isometric-assets/sprites/visitor-sheet-clean.png", width: 1254, height: 1254,
    cols: 4, rows: 4, frames: 4, frameWidth: 313.5, frameHeight: 313.5,
    facings: ["SW", "SE", "NW", "NE"], anchor: [0.5, 0.965],
    idleFrame: 0, walkFrames: [1, 2, 3, 2], fps: 7
  }
};

