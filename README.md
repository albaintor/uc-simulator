# Simulator for UC integration drivers

This project simulates the Unfolded Circle Remote's WebSocket communication with integration drivers. It lets you:

- Launch the integration setup flow and enter configuration values.
- Inspect entities exposed by configured integrations, including media players, sensors, selects and numbers.
- Observe real-time media-player, sensor, select and number updates.
- Select between multiple exposed media players.
- Send media-player commands and Number commands (set value, increment and decrement).
- Test Number custom step values and transition durations.
- Browse and search media with pagination.

Number entity support follows the UC Number specification, including:

- Numeric bounds, step size and decimal precision.
- All documented Number device classes and default units.
- `auto`, `slider` and `stepper` display-mode behavior.
- A simulator-local display selector to switch between Auto, Slider and Stepper when bounds permit; slider release sends one `set_value` command.
- Readable and write-only values.
- Optional transition support and `set_value` duration.
- Validation of entity definitions, state updates and command parameters.
- Updated Number definitions through the `entity_available` event.

Run your integration driver first, then start the simulator:

```bash
python test_driver.py
```

Set `UC_INTEGRATION_INTERFACE` and `UC_INTEGRATION_HTTP_PORT` to the IP address and port of the running integration driver. For example:

```bash
export UC_INTEGRATION_INTERFACE=192.168.1.60
export UC_INTEGRATION_HTTP_PORT=9090
```

Install dependencies first if needed:

```bash
python -m pip install -r requirements.txt
```

## Versioning

We use [SemVer](http://semver.org/) for versioning. For the versions available, see the
[tags and releases in this repository](https://github.com/albaintor/integration-kodi/releases).

## Changelog

The major changes found in each new release are listed in the [changelog](CHANGELOG.md)
and under the GitHub [releases](https://github.com/albaintor/integration-kodi/releases).

## Contributions

Please read our [contribution guidelines](CONTRIBUTING.md) before opening a pull request.

## License

This project is licensed under the [**Mozilla Public License 2.0**](https://choosealicense.com/licenses/mpl-2.0/).
See the [LICENSE](LICENSE) file for details.


