import type { ButtonHTMLAttributes } from 'react'
import styles from './Button.module.css'

/**
 * `variant` is a closed set of visual styles (not a free-form className)
 * so every button in the app stays visually consistent with the design
 * system instead of accumulating one-off styles per page.
 */
interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'ghost'
}

export function Button({ variant = 'primary', className, ...rest }: ButtonProps) {
  const classes = [styles.button, styles[variant], className].filter(Boolean).join(' ')
  return <button className={classes} {...rest} />
}
