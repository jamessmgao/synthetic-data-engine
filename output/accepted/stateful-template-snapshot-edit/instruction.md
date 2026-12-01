Users edit a template with `edit` and capture its current definition with `snap`. After an edit, rendering the edited template must use the edited field expression. Rendering a snapshot must keep using the definition captured when `snap` ran, even if the original template is edited later.

Please fix the command at `/app/world` and keep normal `set`, `tmpl`, `edit`, `snap`, and `render` behavior working. Each invocation has its own state.
