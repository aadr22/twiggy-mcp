type Line = { for_person?: string | null };

/** The API calls the signed-in user "me". */
export const personLabel = (name: string) => (name === "me" ? "You" : name);

/** Shared dishes first, then one section for each person with dishes of their own. */
export function cartSections<T extends Line>(items: T[]): { title: string; lines: T[] }[] {
  const people = [...new Set(items.map((i) => i.for_person ?? null))].sort((a, b) => Number(a !== null) - Number(b !== null));
  return people.map((person) => ({
    title: person === null ? "Shared by everyone" : person === "me" ? "Just for you" : `Just for ${person}`,
    lines: items.filter((i) => (i.for_person ?? null) === person),
  }));
}
