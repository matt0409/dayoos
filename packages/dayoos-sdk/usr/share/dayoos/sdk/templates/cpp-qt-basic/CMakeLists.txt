cmake_minimum_required(VERSION 3.16)
project({{SLUG}} VERSION 1.0.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_AUTOMOC ON)

find_package(Qt6 REQUIRED COMPONENTS Widgets)

add_executable({{SLUG}} src/main.cpp)
target_link_libraries({{SLUG}} PRIVATE Qt6::Widgets)
install(TARGETS {{SLUG}} RUNTIME DESTINATION bin)
