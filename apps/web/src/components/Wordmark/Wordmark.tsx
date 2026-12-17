import styles from "./Wordmark.module.css";

/**
 * The "ılektron" wordmark; size and weight come from the parent's font. The dotless ı is only
 * drawn (see the CSS): the text is a plain "i", so the name reads, matches and copies as "ilektron".
 */
export function Wordmark() {
  return (
    <>
      <span className={styles.i}>i</span>lektron
    </>
  );
}
