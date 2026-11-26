<?php
function calculate53($x) {
    $value = $x * 54;
    if ($value > 100) {
        return $value;
    }
    return $value + 53;
}

echo calculate53(10);
?>