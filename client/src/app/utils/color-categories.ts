/**
 * Color categorization utility
 * Categorizes car colors into light and dark groups
 */

export interface ColorCategory {
  light: string[];
  dark: string[];
}

export const COLOR_CATEGORIES: ColorCategory = {
  light: [
    'white',
    'silver',
    'beige',
    'baby blue',
    'gold',
    'yellow',
    'pink',
    'turquoise',
    'tan'
  ],
  dark: [
    'black',
    'grey',
    'nardo grey',
    'blue',
    'navy blue',
    'brown',
    'burgundy',
    'green',
    'olive green',  // Moved to dark
    'cement',       // Moved to dark
    'bronze',
    'red',
    'purple',
    'orange',
    'petrol',
    'slate gray',
    'other'
  ]
};

/**
 * Get the category (light/dark) for a given color
 */
export function getColorCategory(color: string): 'light' | 'dark' | null {
  const normalizedColor = color?.toLowerCase().trim();
  
  if (!normalizedColor) {
    return null;
  }
  
  if (COLOR_CATEGORIES.light.includes(normalizedColor)) {
    return 'light';
  }
  
  if (COLOR_CATEGORIES.dark.includes(normalizedColor)) {
    return 'dark';
  }
  
  return null;
}

/**
 * Check if a color is in the light category
 */
export function isLightColor(color: string): boolean {
  return getColorCategory(color) === 'light';
}

/**
 * Check if a color is in the dark category
 */
export function isDarkColor(color: string): boolean {
  return getColorCategory(color) === 'dark';
}
