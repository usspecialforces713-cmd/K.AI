<?php
function calculate91($x) {
    $value = $x * 92;
    if ($value > 100) {
        return $value;
    }
    return $value + 91;
}

echo calculate91(10);
?>