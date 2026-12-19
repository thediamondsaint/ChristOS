"use strict";

const bookNames = [
  "Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy", "Joshua", "Judges", "Ruth",
  "1 Samuel", "2 Samuel", "1 Kings", "2 Kings", "1 Chronicles", "2 Chronicles",
  "Ezra", "Nehemiah", "Esther", "Job", "Psalms", "Proverbs", "Ecclesiastes", "Song of Solomon",
  "Isaiah", "Jeremiah", "Lamentations", "Ezekiel", "Daniel", "Hosea", "Joel", "Amos",
  "Obadiah", "Jonah", "Micah", "Nahum", "Habakkuk", "Zephaniah", "Haggai", "Zechariah", "Malachi",
  "Matthew", "Mark", "Luke", "John", "Acts", "Romans", "1 Corinthians", "2 Corinthians",
  "Galatians", "Ephesians", "Philippians", "Colossians", "1 Thessalonians", "2 Thessalonians",
  "1 Timothy", "2 Timothy", "Titus", "Philemon", "Hebrews", "James", "1 Peter", "2 Peter",
  "1 John", "2 John", "3 John", "Jude", "Revelation"
];
const codes = Object.keys(scripture);
const locations = codes.flatMap(code => Object.keys(scripture[code]).map(chapter => [code, chapter]));
const bookSelect = document.querySelector("#book");
const chapterSelect = document.querySelector("#chapter");
const title = document.querySelector("#passage-title");
const passage = document.querySelector("#passage");
const previous = document.querySelector("#previous");
const next = document.querySelector("#next");

const storageKey = "christos-scripture-position";
let saved = "";
try {
  saved = localStorage.getItem(storageKey) || "";
} catch {
  // Firefox can run without storage access for local files.
}

function findLocation(reference) {
  return locations.findIndex(location => location.join("-") === reference);
}

function show(index) {
  const [code, chapter] = locations[index];
  if (bookSelect.value !== code || !chapterSelect.options.length) {
    bookSelect.value = code;
    chapterSelect.replaceChildren(...Object.keys(scripture[code]).map(number => new Option(number)));
  }

  chapterSelect.value = chapter;
  title.textContent = bookNames[codes.indexOf(code)] + " " + chapter;
  const verses = scripture[code][chapter].map(([number, text]) => {
    const paragraph = document.createElement("p");
    const verse = document.createElement("sup");
    verse.textContent = number;
    paragraph.append(verse, text);
    return paragraph;
  });
  passage.replaceChildren(...verses);
  previous.disabled = index === 0;
  next.disabled = index === locations.length - 1;
  const reference = code + "-" + chapter;
  if (location.hash !== "#" + reference) {
    history.replaceState(null, "", "#" + reference);
  }
  try {
    localStorage.setItem(storageKey, reference);
  } catch {
    // Reading and navigation still work when storage is disabled.
  }
}

bookSelect.replaceChildren(...codes.map((code, index) => new Option(bookNames[index], code)));
bookSelect.addEventListener("change", () => {
  chapterSelect.replaceChildren();
  show(findLocation(bookSelect.value + "-1"));
});
chapterSelect.addEventListener("change", () => show(findLocation(bookSelect.value + "-" + chapterSelect.value)));
previous.addEventListener("click", () => show(findLocation(location.hash.slice(1)) - 1));
next.addEventListener("click", () => show(findLocation(location.hash.slice(1)) + 1));
const fromLink = findLocation(location.hash.slice(1));
const fromStorage = findLocation(saved);
show(fromLink >= 0 ? fromLink : fromStorage >= 0 ? fromStorage : findLocation("JOH-1"));
