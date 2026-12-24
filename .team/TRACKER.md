# Tracker

Permanence's own work orders, for the project team (the bakehouse plugin). Ids are `W<n>`. Each item
has the fields the plugin's `/bakehouse:change` command names: `id`, `need`, `evidence`, `layer`,
`gates`, `expected`, `mustNotMove`, `decided`, `serves` and `ground`.

An item is written here only after the owner has decided the change. `gates` names gate ids from
`.team/gates.json`. `expected` and `mustNotMove` name keys of the measured file: each key is one
test, `<module>.<Class>.<test>`, and its value is `pass`, `fail`, `error` or `skip`.

No item names a person, a company, or anything from an owner's own Permanence.
