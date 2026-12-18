cmake_minimum_required(VERSION 3.16)
project(peel_achievements LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Built on their own, the tests and the checker are wanted. Pulled into the emulator with
# add_subdirectory(), only the library is.
if (CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    set(PEEL_ACH_STANDALONE ON)
else()
    set(PEEL_ACH_STANDALONE OFF)
endif()
option(PEEL_ACH_BUILD_TOOLS "Build peel-ach-check" ${PEEL_ACH_STANDALONE})
option(PEEL_ACH_BUILD_TESTS "Build the engine tests" ${PEEL_ACH_STANDALONE})

include(FetchContent)

# rcheevos evaluates the triggers. A parent project that already has an `rcheevos` target
# (or sets PEEL_ACH_RCHEEVOS_DIR to a checkout) is used as is; otherwise a pinned release is
# downloaded. Only the offline runtime is built: no networking, no hashing.
if (NOT TARGET rcheevos)
    if (NOT PEEL_ACH_RCHEEVOS_DIR)
        FetchContent_Declare(rcheevos_src
            GIT_REPOSITORY https://github.com/RetroAchievements/rcheevos.git
            GIT_TAG v12.5.0
            GIT_SHALLOW TRUE
        )
        FetchContent_GetProperties(rcheevos_src)
        if (NOT rcheevos_src_POPULATED)
            FetchContent_Populate(rcheevos_src)
        endif()
        set(PEEL_ACH_RCHEEVOS_DIR ${rcheevos_src_SOURCE_DIR})
    endif()

    file(GLOB PEEL_ACH_RCHEEVOS_SOURCES ${PEEL_ACH_RCHEEVOS_DIR}/src/rcheevos/*.c)
    add_library(rcheevos STATIC
        ${PEEL_ACH_RCHEEVOS_SOURCES}
        ${PEEL_ACH_RCHEEVOS_DIR}/src/rc_compat.c
        ${PEEL_ACH_RCHEEVOS_DIR}/src/rc_util.c
        ${PEEL_ACH_RCHEEVOS_DIR}/src/rhash/md5.c
    )
    target_include_directories(rcheevos PUBLIC ${PEEL_ACH_RCHEEVOS_DIR}/include)
    set_target_properties(rcheevos PROPERTIES POSITION_INDEPENDENT_CODE ON)
    if (MSVC)
        target_compile_definitions(rcheevos PRIVATE _CRT_SECURE_NO_WARNINGS)
        target_compile_options(rcheevos PRIVATE /W0)
    else()
        target_compile_options(rcheevos PRIVATE -w)
    endif()
endif()

if (NOT TARGET nlohmann_json::nlohmann_json)
    FetchContent_Declare(nlohmann_json
        URL https://github.com/nlohmann/json/releases/download/v3.11.3/json.tar.xz
        URL_HASH SHA256=d6c65aca6b1ed68e7a182f4757257b107ae403032760ed6ef121c9d55e81757d
    )
    FetchContent_MakeAvailable(nlohmann_json)
endif()

add_library(peel_achievements STATIC
    engine/include/peel/achievements.h
    engine/include/peel/achievements_c.h
    engine/src/achievements.cpp
    engine/src/achievements_c.cpp
    engine/src/trigger_check.c
    engine/src/trigger_check.h
)
target_include_directories(peel_achievements PUBLIC engine/include)
# trigger_check.c reads rcheevos' internal header.
if (NOT PEEL_ACH_RCHEEVOS_DIR)
    message(FATAL_ERROR "Set PEEL_ACH_RCHEEVOS_DIR to the rcheevos checkout the `rcheevos` target was built from")
endif()
target_include_directories(peel_achievements PRIVATE ${PEEL_ACH_RCHEEVOS_DIR}/src/rcheevos)
target_link_libraries(peel_achievements PRIVATE rcheevos nlohmann_json::nlohmann_json)
set_target_properties(peel_achievements PROPERTIES POSITION_INDEPENDENT_CODE ON)
if (MSVC)
    target_compile_options(peel_achievements PRIVATE /W4)
else()
    target_compile_options(peel_achievements PRIVATE -Wall -Wextra)
endif()

if (PEEL_ACH_BUILD_TOOLS)
    add_executable(peel-ach-check engine/tools/check_main.cpp)
    target_link_libraries(peel-ach-check PRIVATE peel_achievements)
endif()

if (PEEL_ACH_BUILD_TESTS)
    enable_testing()
    add_executable(engine_test engine/tests/engine_test.cpp)
    target_link_libraries(engine_test PRIVATE peel_achievements)
    add_test(NAME engine_test
        COMMAND engine_test ${CMAKE_CURRENT_SOURCE_DIR}/examples/0004000000FFFF00.json)

    add_executable(c_api_test engine/tests/c_api_test.c)
    target_link_libraries(c_api_test PRIVATE peel_achievements)
    add_test(NAME c_api_test
        COMMAND c_api_test ${CMAKE_CURRENT_SOURCE_DIR}/examples/0004000000FFFF00.json
                ${CMAKE_CURRENT_BINARY_DIR})
endif()
