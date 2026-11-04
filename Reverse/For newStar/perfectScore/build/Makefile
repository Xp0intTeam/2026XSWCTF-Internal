SOURCES=Ui.cpp Block.cpp Well.cpp BlockPosition.cpp Config.cpp BlockChooser.cpp BastetBlockChooser.cpp Secret.cpp
CXX=clang++
MAIN=main.cpp
TESTS=Test.cpp
PROGNAME=bastet
BOOST_PO?=-lboost_program_options
CRYPTO?=-lcrypto -lzstd -lz -llzma
LDFLAGS+=-static-pie -fPIE -O3 -flto=full -lncurses $(BOOST_PO) -ltinfo $(CRYPTO)
#CXXFLAGS+=-ggdb -Wall
CXXFLAGS+=-DNDEBUG -O3 -Wall -flto=full -fPIE -static-pie
#CXXFLAGS+=-pg
#LDFLAGS+=-pg
#CXXFLAGS+=-static
#LDFLAGS+=-static

all: $(PROGNAME) $(TESTS:.cpp=)

Test: $(SOURCES:.cpp=.o) $(TESTS:.cpp=.o)
	$(CXX) -o $(TESTS:.cpp=) $(SOURCES:.cpp=.o) $(TESTS:.cpp=.o) $(LDFLAGS) 

secret_data.h:
	python3 gen_secret.py

depend: secret_data.h *.hpp $(SOURCES) $(MAIN) $(TESTS)
	$(CXX) -MM $(SOURCES) $(MAIN) $(TESTS)> depend

include depend

$(PROGNAME): $(SOURCES:.cpp=.o) $(MAIN:.cpp=.o)
	$(CXX) -o $(PROGNAME) $(SOURCES:.cpp=.o) $(MAIN:.cpp=.o) $(LDFLAGS) 

clean:
	rm -f $(SOURCES:.cpp=.o) $(TESTS:.cpp=.o) $(MAIN:.cpp=.o) $(PROGNAME)

mrproper: clean
	rm -f *~
