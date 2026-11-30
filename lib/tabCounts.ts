// lib/tabCounts.ts: the OPEN tab's count on the barter screen.
import type { OpenTradeItem } from '@/types/index';

/** Posts in your QUERIES and OFFERS decks, each counted once (a post with
 *  several questions or offers, or in both decks, is one). */
export function countOpenPosts(...decks: OpenTradeItem[][]): number {
  const ids = new Set<string>();
  for (const deck of decks) {
    for (const item of deck) {
      const id = item.post?._id;
      if (id) ids.add(id);
    }
  }
  return ids.size;
}
