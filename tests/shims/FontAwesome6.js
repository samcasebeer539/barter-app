// The app imports the icon set directly ('@expo/vector-icons/FontAwesome6'),
// so only its font is bundled (the index pulls in all 15 sets, ~4 MB). Most
// tests mock the index ('@expo/vector-icons'); this sends the direct import
// there, so those mocks still apply. A test can mock the direct path too.
module.exports = require('@expo/vector-icons').FontAwesome6;
