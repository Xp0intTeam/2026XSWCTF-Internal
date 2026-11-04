// Sanity check for the ChampionCheck() gate. Not part of the game build:
//
//   clang++ -O2 -o TestSecret TestSecret.cpp Secret.cpp -lcrypto
//   ./TestSecret "$(python3 -c 'import json;print(json.load(open("secret.json"))["flag"])')"

#include "Secret.hpp"

#include <cstdlib>
#include <iostream>
#include <string>

using namespace Bastet;
using namespace std;

static int failures=0;

static void check(const string &what, bool got, bool expected){
  if(got!=expected){
    ++failures;
    cout<<"FAIL: "<<what<<": got "<<got<<", expected "<<expected<<endl;
  }else{
    cout<<"ok  : "<<what<<endl;
  }
}

int main(int argc, char **argv){
  if(argc!=2){
    cout<<"usage: "<<argv[0]<<" <flag>"<<endl;
    return 2;
  }
  const string flag=argv[1];
  const int target=5000;

  check("the flag at the exact score",        ChampionCheck(target,flag),     true);
  check("the flag at one point less",         ChampionCheck(target-100,flag), false);
  check("the flag at zero points",            ChampionCheck(0,flag),          false);
  check("a wrong name at the exact score",    ChampionCheck(target,"champion"),false);
  check("an empty name at the exact score",   ChampionCheck(target,""),       false);
  check("the flag padded with junk",          ChampionCheck(target,flag+"x"), false);

  cout<<(failures?"FAILURES: ":"all good, failures: ")<<failures<<endl;
  return failures!=0;
}
