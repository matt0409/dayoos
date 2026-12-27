// {{APP_NAME}} — basic Dayo desktop application (C++ + Qt 6).
// Experimental SDK template: needs qt6-base-dev + cmake
// (`dayo doctor` reports both). Build: `dayo build .`
// runs the build.command declared in dayo.json.
#include <QApplication>
#include <QLabel>
#include <QMainWindow>
#include <QVBoxLayout>
#include <QWidget>

int main(int argc, char *argv[])
{
    QApplication app(argc, argv);
    QMainWindow window;
    window.setWindowTitle(QStringLiteral("{{APP_NAME}}"));
    auto *central = new QWidget(&window);
    auto *layout = new QVBoxLayout(central);
    layout->addWidget(new QLabel(
        QStringLiteral("Hello from {{APP_NAME}}!")));
    window.setCentralWidget(central);
    window.resize(640, 420);
    window.show();
    return app.exec();
}
