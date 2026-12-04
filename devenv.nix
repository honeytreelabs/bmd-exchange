{ pkgs, lib, config, inputs, ... }:

let
  weasyprintNativeDeps = with pkgs; [
    glib
    pango
    harfbuzz
    fontconfig
    libjpeg
    openjpeg
    libffi
  ];
in
{
  # https://devenv.sh/basics/
  env.GREET = "devenv";
  env.LD_LIBRARY_PATH = lib.makeLibraryPath weasyprintNativeDeps;

  # https://devenv.sh/packages/
  packages = [
    pkgs.git
    pkgs.age
    pkgs.sops
  ] ++ weasyprintNativeDeps;

  # https://devenv.sh/languages/
  # languages.rust.enable = true;

  # https://devenv.sh/languages/
  languages.python = {
    enable = true;
    version = "3.14";
    venv.enable = true;
    uv.enable = true;
    uv.sync.enable = true;
  };

  dotenv.disableHint = true;

  # https://devenv.sh/processes/
  # processes.dev.exec = "${lib.getExe pkgs.watchexec} -n -- ls -la";

  # https://devenv.sh/services/
  # services.postgres.enable = true;

  # https://devenv.sh/tasks/
  # tasks = {
  #   "myproj:setup".exec = "mytool build";
  #   "devenv:enterShell".after = [ "myproj:setup" ];
  # };

  # https://devenv.sh/tests/
  enterTest = ''
    echo "Running tests"
    git --version | grep --color=auto "${pkgs.git.version}"
  '';

  # https://devenv.sh/git-hooks/
  # git-hooks.hooks.shellcheck.enable = true;

  # See full reference at https://devenv.sh/reference/options/
}
