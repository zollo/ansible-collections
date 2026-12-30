# zollo.windows.docker

Install Docker Engine on Windows Server from the packages of Docker, write its configuration and download
images. Or remove it.

## Requirements

- Windows Server 2019 or later.
- Access to `download.docker.com`, or a copy of the zip file on a web server of your own.
- The `ansible.windows` and `microsoft.ad` collections, which are installed with `zollo.windows`.

## Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `docker_state` | `present` | `present` or `absent` |
| `docker_version` | `29.10.2` | Version of Docker Engine |
| `docker_download_url` | | URL of the zip file |
| `docker_install_path` | `C:\Program Files\Docker` | Folder of the program |
| `docker_daemon_config` | `{}` | Content of `daemon.json` |
| `docker_images` | `[]` | Images to download |
| `docker_remove_data` | `false` | Whether `absent` also removes the images, containers and volumes in `C:\ProgramData\docker` |

`ansible-doc --type role zollo.windows.docker` shows every key with its values.

## Example

```yaml
- name: Set up a container host
  hosts: containers
  gather_facts: false
  roles:
    - role: zollo.windows.docker
      vars:
        docker_daemon_config:
          data-root: D:\docker
        docker_images:
          - mcr.microsoft.com/windows/nanoserver:ltsc2025
```

## Good to know

- The role changes the version in both directions, and restarts Docker for that. Containers without a restart
  policy stay stopped.
- Docker listens on a named pipe only. Set `hosts` in `docker_daemon_config` to open a port, and protect it
  with TLS.
- The role downloads an image once. It does not look for a newer one with the same tag.

The role is idempotent and supports check mode. It is not atomic, so run it again when a run fails. To roll
back an update, set `docker_version` to the old version. To roll back an installation, use `docker_state:
absent`.

## License

GPL-3.0-or-later. Author: Joe Zollo ([@zollo](https://github.com/zollo))
