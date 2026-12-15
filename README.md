# ha-protondrive

Agent de sauvegarde Home Assistant vers Proton Drive.

Les sauvegardes apparaissent comme une destination dans **Paramètres → Système →
Sauvegardes**, et Home Assistant gère lui-même la rétention.

## Prérequis

Le service [protondrive-bridge](https://github.com/Aarklendoia/protondrive-bridge)
doit tourner sur une machine joignable par Home Assistant. Il embarque la CLI
Proton Drive, qui ne fonctionne pas dans l'image Alpine de Home Assistant.

## Installation

1. HACS → Dépôts personnalisés → `https://github.com/Aarklendoia/ha-protondrive` (Intégration).
2. Installer **Proton Drive**, redémarrer Home Assistant.
3. Ajouter l'intégration, renseigner l'URL du service et son jeton.
4. Dans les réglages de sauvegarde automatique, cocher **Proton Drive**.

## Reste à faire

- Tests (pytest-homeassistant-custom-component).
- Reconfiguration / réauthentification du jeton.
- Retirer ensuite le timer systemd et `sensor.sauvegarde_hors_site` sur htpc.
