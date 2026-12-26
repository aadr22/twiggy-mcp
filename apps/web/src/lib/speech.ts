/** Genie's written reply turned into words a speech engine reads well. */
export function speakable(markdown: string): string {
  const hindi = isHindi(markdown);
  return markdown
    .replace(/\[([^\]]*)\]\([^)]*\)/g, "$1")
    .replace(/https?:\/\/\S+/g, "")
    .replace(/₹\s?(\d[\d,]*)/g, (_, n: string) => `${n.replaceAll(",", "")} ${hindi ? "रुपये" : "rupees"}`)
    .replace(/^\s*(?:[-*+]|\d+\.|#{1,6})\s+/gm, "")
    .replace(/[*_`~|>#]/g, "")
    .replace(/\p{Extended_Pictographic}|\u{FE0F}/gu, "")
    .split("\n").map((line) => line.trim()).filter(Boolean)
    .map((line) => (/[.!?:,।]$/.test(line) ? line : `${line}.`))
    .join(" ");
}

/** Devanagari text needs a Hindi voice; English and Hinglish are read by an Indian English one. */
export const isHindi = (text: string): boolean => /\p{Script=Devanagari}/u.test(text);

const MAX_CHUNK = 180;

/** Sentences grouped into short pieces: some browsers cut one long utterance off after about 15 seconds. */
export function chunks(text: string, max = MAX_CHUNK): string[] {
  const out: string[] = [];
  for (const sentence of text.split(/(?<=[.!?।])\s+/).filter(Boolean)) {
    const last = out.at(-1);
    if (last !== undefined && last.length + sentence.length < max) out[out.length - 1] = `${last} ${sentence}`;
    else out.push(sentence);
  }
  return out;
}
