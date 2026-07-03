# Applied via CMAKE_PROJECT_INCLUDE when building with the Coco toolchain
# (QGC_ENABLE_COCO, see COCO.md).

# CocoQML-instrumented QML compiles with qmlcachegen and runs fine, but qmlsc
# rejects it; hiding the optional qmlsc package makes every qt_add_qml_module
# fall back to qmlcachegen.
set(CMAKE_DISABLE_FIND_PACKAGE_Qt6QmlCompilerPlusPrivateTools TRUE)

# The Coco toolchain disables precompiled headers (CoverageScanner cannot
# process them); force-include the PCH header so the sources that relied on
# it still see <mavlink.h>/Qt. Main target only: a global flag would break
# the compiler tests that run before MAVLink is fetched.
if(CMAKE_PROJECT_NAME STREQUAL "QGroundControl")
    function(_qgc_coco_force_include_pch)
        if(TARGET ${CMAKE_PROJECT_NAME})
            if(MSVC)
                set(_force_include "/FI${CMAKE_SOURCE_DIR}/src/pch.h")
            else()
                set(_force_include "SHELL:-include ${CMAKE_SOURCE_DIR}/src/pch.h")
            endif()
            target_compile_options(${CMAKE_PROJECT_NAME} PRIVATE
                "$<$<COMPILE_LANGUAGE:CXX>:${_force_include}>"
            )
        endif()
    endfunction()
    cmake_language(DEFER DIRECTORY "${CMAKE_SOURCE_DIR}" CALL _qgc_coco_force_include_pch)
endif()
