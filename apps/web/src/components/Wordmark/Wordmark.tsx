import styles from "./Wordmark.module.css";

/** The "ılektron" wordmark; size and weight come from the parent's font. */
export function Wordmark() {
  return (
    <>
      <span className={styles.i}>ı</span>lektron
    </>
  );
}
