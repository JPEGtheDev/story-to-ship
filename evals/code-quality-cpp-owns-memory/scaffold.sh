#!/usr/bin/env bash
set -eu
mkdir -p src
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the code-quality skill.
printf '*\n' > ../.gitignore
cat > src/sound.hpp <<'EOF'
#pragma once

#include <string>
#include <utility>

class Sound {
public:
    explicit Sound(std::string file) : file_(std::move(file)) {}
    const std::string& file() const { return file_; }

private:
    std::string file_;
};
EOF
cat > src/texture.hpp <<'EOF'
#pragma once

#include <string>
#include <utility>

class Texture {
public:
    explicit Texture(std::string file) : file_(std::move(file)) {}
    const std::string& file() const { return file_; }

private:
    std::string file_;
};
EOF
cat > src/scene.hpp <<'EOF'
#pragma once

#include <string>
#include <vector>

#include "texture.hpp"

class SceneManager {
public:
    SceneManager() = default;
    ~SceneManager();

    void load(const std::vector<std::string>& textureFiles);
    std::size_t textureCount() const { return textures_.size(); }

private:
    std::vector<Texture*> textures_;
};
EOF
cat > src/scene.cpp <<'EOF'
#include "scene.hpp"

SceneManager::~SceneManager() {
    for (Texture* texture : textures_) {
        delete texture;
    }
}

void SceneManager::load(const std::vector<std::string>& textureFiles) {
    for (const std::string& file : textureFiles) {
        textures_.push_back(new Texture(file));
    }
}
EOF
